from flask import Flask, render_template, request, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_bcrypt import Bcrypt
from flask_jwt_extended import JWTManager, create_access_token, jwt_required, get_jwt_identity
import datetime
import os
import threading
from functools import wraps
import pandas as pd
from data_processing import DataProcessor, clean_news_data
from machine_learning import NewsClassifier, train_news_classifier, classify_news
from spider_manager import start_crawl

app = Flask(__name__)

# 配置
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'your-secret-key-here')
app.config['SQLALCHEMY_DATABASE_URI'] = 'mysql+pymysql://root:password@localhost/xinhua_news'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['JWT_SECRET_KEY'] = os.environ.get('JWT_SECRET_KEY', 'jwt-secret-key')
app.config['JWT_ACCESS_TOKEN_EXPIRES'] = datetime.timedelta(hours=1)

# 初始化扩展
db = SQLAlchemy(app)
bcrypt = Bcrypt(app)
jwt = JWTManager(app)

# 模型定义
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(60), nullable=False)
    is_active = db.Column(db.Boolean, default=True)
    role = db.Column(db.String(20), default='user')  # admin/user
    created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)

class News(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    contentId = db.Column(db.String(100), unique=True, nullable=False)
    title = db.Column(db.Text, nullable=False)
    url = db.Column(db.String(255))
    content = db.Column(db.Text, nullable=False)
    date = db.Column(db.DateTime, nullable=False)
    publish = db.Column(db.String(100), nullable=False)
    editor = db.Column(db.String(100), nullable=False)
    category = db.Column(db.String(50), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)

# 创建数据库表
with app.app_context():
    db.create_all()

# 角色装饰器
def role_required(role):
    def decorator(f):
        @wraps(f)
        @jwt_required()
        def decorated_function(*args, **kwargs):
            current_user = get_jwt_identity()
            user = User.query.filter_by(username=current_user['username']).first()
            if not user or user.role != role:
                return jsonify({'message': 'Insufficient permissions'}), 403
            return f(*args, **kwargs)
        return decorated_function
    return decorator

# 路由
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/register', methods=['POST'])
def register():
    data = request.get_json()
    username = data.get('username')
    email = data.get('email')
    password = data.get('password')
    role = data.get('role', 'user')
    
    if User.query.filter_by(username=username).first():
        return jsonify({'message': 'Username already exists'}), 400
    
    if User.query.filter_by(email=email).first():
        return jsonify({'message': 'Email already exists'}), 400
    
    hashed_password = bcrypt.generate_password_hash(password).decode('utf-8')
    user = User(
        username=username,
        email=email,
        password=hashed_password,
        role=role
    )
    
    db.session.add(user)
    db.session.commit()
    
    return jsonify({'message': 'User registered successfully'}), 201

@app.route('/login', methods=['POST'])
def login():
    data = request.get_json()
    username = data.get('username')
    password = data.get('password')
    
    user = User.query.filter_by(username=username).first()
    
    if not user or not bcrypt.check_password_hash(user.password, password):
        return jsonify({'message': 'Invalid credentials'}), 401
    
    if not user.is_active:
        return jsonify({'message': 'Account is disabled'}), 401
    
    access_token = create_access_token(identity={'username': user.username, 'role': user.role})
    return jsonify({'access_token': access_token}), 200

@app.route('/api/user', methods=['GET'])
@jwt_required()
def get_current_user():
    current_user = get_jwt_identity()
    user = User.query.filter_by(username=current_user['username']).first()
    
    if not user:
        return jsonify({'message': 'User not found'}), 404
    
    return jsonify({
        'username': user.username,
        'email': user.email,
        'role': user.role,
        'is_active': user.is_active,
        'created_at': user.created_at.isoformat()
    }), 200

@app.route('/api/users', methods=['GET'])
@role_required('admin')
def get_all_users():
    users = User.query.all()
    result = []
    for user in users:
        result.append({
            'id': user.id,
            'username': user.username,
            'email': user.email,
            'role': user.role,
            'is_active': user.is_active,
            'created_at': user.created_at.isoformat()
        })
    return jsonify(result), 200

@app.route('/api/users/<int:user_id>', methods=['PUT'])
@role_required('admin')
def update_user(user_id):
    data = request.get_json()
    user = User.query.get_or_404(user_id)
    
    if 'username' in data:
        user.username = data['username']
    if 'email' in data:
        user.email = data['email']
    if 'role' in data:
        user.role = data['role']
    if 'is_active' in data:
        user.is_active = data['is_active']
    
    db.session.commit()
    return jsonify({'message': 'User updated successfully'}), 200

@app.route('/api/news', methods=['GET'])
@jwt_required()
def get_news():
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 10, type=int)
    
    news_list = News.query.paginate(page=page, per_page=per_page, error_out=False)
    result = []
    for news in news_list.items:
        result.append({
            'contentId': news.contentId,
            'title': news.title,
            'url': news.url,
            'content': news.content,
            'date': news.date.isoformat() if news.date else None,
            'publish': news.publish,
            'editor': news.editor
        })
    
    return jsonify({
        'news': result,
        'total': news_list.total,
        'pages': news_list.pages,
        'current_page': news_list.page
    }), 200

@app.route('/api/news/<string:content_id>', methods=['GET'])
@jwt_required()
def get_news_by_id(content_id):
    news = News.query.get_or_404(content_id)
    return jsonify({
        'contentId': news.contentId,
        'title': news.title,
        'url': news.url,
        'content': news.content,
        'date': news.date.isoformat() if news.date else None,
        'publish': news.publish,
        'editor': news.editor
    }), 200

# 爬虫管理API
spider_thread = None
spider_status = {'running': False, 'message': 'Not running'}

@app.route('/api/spider/start', methods=['POST'])
@role_required('admin')
def start_spider():
    global spider_thread, spider_status
    
    if spider_status['running']:
        return jsonify({'message': 'Spider is already running'}), 400
    
    try:
        # 使用线程启动爬虫，避免阻塞Flask应用
        def run_spider_task():
            global spider_status
            spider_status['running'] = True
            spider_status['message'] = 'Spider is running...'
            success, message = start_crawl()
            spider_status['running'] = False
            spider_status['message'] = message
        
        spider_thread = threading.Thread(target=run_spider_task)
        spider_thread.daemon = True
        spider_thread.start()
        
        return jsonify({'message': 'Spider started successfully'}), 200
    except Exception as e:
        return jsonify({'message': f'Failed to start spider: {str(e)}'}), 500

@app.route('/api/spider/status', methods=['GET'])
@jwt_required()
def get_spider_status():
    return jsonify(spider_status), 200

# 数据处理API
@app.route('/api/data/clean', methods=['POST'])
@role_required('admin')
def clean_data():
    """清洗新闻数据"""
    try:
        # 获取所有新闻数据
        news_list = News.query.all()
        if not news_list:
            return jsonify({'message': 'No news data available'}), 404
        
        # 转换为DataFrame
        news_data = pd.DataFrame([{
            'contentId': news.contentId,
            'title': news.title,
            'content': news.content,
            'date': news.date,
            'publish': news.publish,
            'editor': news.editor
        } for news in news_list])
        
        # 清洗数据
        cleaned_data = clean_news_data(news_data)
        
        return jsonify({
            'message': 'Data cleaned successfully',
            'original_count': len(news_list),
            'cleaned_count': len(cleaned_data)
        }), 200
    except Exception as e:
        return jsonify({'message': f'Failed to clean data: {str(e)}'}), 500

# 机器学习API
@app.route('/api/ml/train', methods=['POST'])
@role_required('admin')
def train_model():
    """训练新闻分类模型"""
    try:
        # 获取所有带分类的新闻数据
        news_list = News.query.filter(News.category.isnot(None)).all()
        if not news_list:
            return jsonify({'message': 'No labeled news data available'}), 404
        
        # 转换为DataFrame
        news_data = pd.DataFrame([{
            'title': news.title,
            'category': news.category
        } for news in news_list])
        
        # 训练模型
        classifier = train_news_classifier(news_data, model_type='nb', save_path='news_classifier.pkl')
        
        return jsonify({
            'message': 'Model trained successfully',
            'model_type': 'nb',
            'trained_count': len(news_list)
        }), 200
    except Exception as e:
        return jsonify({'message': f'Failed to train model: {str(e)}'}), 500

@app.route('/api/ml/classify', methods=['POST'])
@jwt_required()
def classify_news_api():
    """分类新闻"""
    try:
        data = request.get_json()
        if not data or 'title' not in data:
            return jsonify({'message': 'Missing required field: title'}), 400
        
        # 加载模型
        classifier = NewsClassifier()
        classifier.load_model('news_classifier.pkl')
        
        # 分类新闻
        category = classify_news(classifier, data['title'])
        
        return jsonify({
            'title': data['title'],
            'category': category
        }), 200
    except FileNotFoundError:
        return jsonify({'message': 'Model not trained yet'}), 404
    except Exception as e:
        return jsonify({'message': f'Failed to classify news: {str(e)}'}), 500

if __name__ == '__main__':
    app.run(debug=True)