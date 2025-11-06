import pandas as pd
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.model_selection import train_test_split, GridSearchCV
from sklearn.naive_bayes import MultinomialNB
from sklearn.linear_model import LogisticRegression
from sklearn.svm import SVC
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import classification_report, confusion_matrix, accuracy_score
from sklearn.pipeline import Pipeline
import pickle
import os

class NewsClassifier:
    """新闻分类器类，提供文本分类功能"""
    
    def __init__(self, model_type='nb'):
        """初始化新闻分类器
        
        参数:
        model_type: str - 模型类型，可选值: 'nb' (朴素贝叶斯), 'lr' (逻辑回归), 'svm' (支持向量机), 'rf' (随机森林)
        """
        self.model_type = model_type
        self.pipeline = None
        self.labels = None
    
    def build_pipeline(self):
        """构建机器学习管道"""
        if self.model_type == 'nb':
            model = MultinomialNB()
        elif self.model_type == 'lr':
            model = LogisticRegression(max_iter=1000)
        elif self.model_type == 'svm':
            model = SVC()
        elif self.model_type == 'rf':
            model = RandomForestClassifier()
        else:
            raise ValueError("Invalid model type. Choose from 'nb', 'lr', 'svm', 'rf'")
        
        self.pipeline = Pipeline([
            ('tfidf', TfidfVectorizer(stop_words='english', max_features=10000)),
            ('classifier', model)
        ])
    
    def train(self, X, y, test_size=0.2, random_state=42):
        """训练模型
        
        参数:
        X: list - 训练文本数据
        y: list - 训练标签
        test_size: float - 测试集比例
        random_state: int - 随机种子
        
        返回:
        dict - 训练结果
        """
        if self.pipeline is None:
            self.build_pipeline()
        
        # 分割数据集
        X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=test_size, random_state=random_state)
        
        # 训练模型
        self.pipeline.fit(X_train, y_train)
        
        # 预测
        y_pred = self.pipeline.predict(X_test)
        
        # 评估
        accuracy = accuracy_score(y_test, y_pred)
        report = classification_report(y_test, y_pred, output_dict=True)
        cm = confusion_matrix(y_test, y_pred)
        
        self.labels = list(set(y))
        
        return {
            'accuracy': accuracy,
            'classification_report': report,
            'confusion_matrix': cm,
            'X_test': X_test,
            'y_test': y_test,
            'y_pred': y_pred
        }
    
    def predict(self, X):
        """预测新数据
        
        参数:
        X: list - 待预测文本数据
        
        返回:
        list - 预测结果
        """
        if self.pipeline is None:
            raise ValueError("Model not trained yet. Please call train() first.")
        
        return self.pipeline.predict(X)
    
    def predict_proba(self, X):
        """预测概率
        
        参数:
        X: list - 待预测文本数据
        
        返回:
        list - 预测概率
        """
        if self.pipeline is None:
            raise ValueError("Model not trained yet. Please call train() first.")
        
        return self.pipeline.predict_proba(X)
    
    def save_model(self, file_path):
        """保存模型
        
        参数:
        file_path: str - 模型保存路径
        """
        if self.pipeline is None:
            raise ValueError("Model not trained yet. Please call train() first.")
        
        with open(file_path, 'wb') as f:
            pickle.dump({
                'pipeline': self.pipeline,
                'model_type': self.model_type,
                'labels': self.labels
            }, f)
    
    def load_model(self, file_path):
        """加载模型
        
        参数:
        file_path: str - 模型加载路径
        """
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"Model file not found: {file_path}")
        
        with open(file_path, 'rb') as f:
            model_data = pickle.load(f)
            
        self.pipeline = model_data['pipeline']
        self.model_type = model_data['model_type']
        self.labels = model_data['labels']
    
    def tune_hyperparameters(self, X, y, param_grid, cv=5):
        """调优超参数
        
        参数:
        X: list - 训练文本数据
        y: list - 训练标签
        param_grid: dict - 超参数网格
        cv: int - 交叉验证折数
        
        返回:
        dict - 调优结果
        """
        if self.pipeline is None:
            self.build_pipeline()
        
        grid_search = GridSearchCV(self.pipeline, param_grid, cv=cv, n_jobs=-1, verbose=1)
        grid_search.fit(X, y)
        
        # 更新最佳模型
        self.pipeline = grid_search.best_estimator_
        
        return {
            'best_params': grid_search.best_params_,
            'best_score': grid_search.best_score_,
            'cv_results': grid_search.cv_results_
        }


def train_news_classifier(news_data, model_type='nb', save_path=None):
    """训练新闻分类器的具体实现
    
    参数:
    news_data: pd.DataFrame - 新闻数据，包含'title'和'category'列
    model_type: str - 模型类型
    save_path: str - 模型保存路径
    
    返回:
    NewsClassifier - 训练好的分类器
    """
    # 准备数据
    X = news_data['title'].tolist()
    y = news_data['category'].tolist()
    
    # 创建分类器
    classifier = NewsClassifier(model_type=model_type)
    
    # 训练模型
    result = classifier.train(X, y)
    
    print(f"模型训练完成，准确率: {result['accuracy']:.2f}")
    print("分类报告:")
    print(classification_report(result['y_test'], result['y_pred']))
    
    # 保存模型
    if save_path:
        classifier.save_model(save_path)
        print(f"模型已保存到: {save_path}")
    
    return classifier


def classify_news(classifier, news_title):
    """分类单条新闻
    
    参数:
    classifier: NewsClassifier - 训练好的分类器
    news_title: str - 新闻标题
    
    返回:
    str - 分类结果
    """
    return classifier.predict([news_title])[0]

if __name__ == "__main__":
    # 测试机器学习模块
    test_data = pd.DataFrame({
        'title': [
            '习近平总书记在全国脱贫攻坚总结表彰大会上的讲话',
            '李克强总理主持召开国务院常务会议',
            '中国成功发射神舟十三号载人飞船',
            '2023年GDP增长目标设定为5%左右',
            '中国队在世界杯预选赛中取得胜利',
            '新冠疫苗加强针接种工作全面展开',
            '人工智能技术在医疗领域的应用取得新突破',
            '全球气候变化峰会达成重要协议'
        ],
        'category': [
            '政治', '政治', '科技', '经济', '体育', '健康', '科技', '环境'
        ]
    })
    
    print("测试数据:")
    print(test_data)
    
    # 训练分类器
    classifier = train_news_classifier(test_data, model_type='nb', save_path='news_classifier.pkl')
    
    # 测试预测
    test_title = "中国经济持续稳定增长"
    prediction = classify_news(classifier, test_title)
    print(f"\n新闻标题: {test_title}")
    print(f"分类结果: {prediction}")
    
    # 加载模型并测试
    loaded_classifier = NewsClassifier()
    loaded_classifier.load_model('news_classifier.pkl')
    prediction2 = classify_news(loaded_classifier, test_title)
    print(f"\n加载模型后分类结果: {prediction2}")
    
    # 清理测试文件
    if os.path.exists('news_classifier.pkl'):
        os.remove('news_classifier.pkl')