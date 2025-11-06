import os
import sys
import json
import datetime
from multiprocessing import Process, Queue
from scrapy.crawler import CrawlerProcess
from scrapy.utils.project import get_project_settings
from xinhua_news.spiders.news import NewsSpider
from app import db, News

# 添加项目根目录到Python路径
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

def run_spider(Q):
    """运行爬虫的函数，用于在子进程中执行"""
    try:
        # 获取Scrapy项目设置
        settings = get_project_settings()
        process = CrawlerProcess(settings)
        
        # 创建爬虫实例并设置队列
        spider = NewsSpider(Q=Q)
        
        # 启动爬虫
        process.crawl(spider)
        process.start()
        
        return True
    except Exception as e:
        print(f"爬虫运行失败: {e}")
        return False

def process_spider_results(results_queue):
    """处理爬虫结果并存储到数据库"""
    while True:
        try:
            result = results_queue.get()
            if result is None:
                break
                
            # 解析爬虫结果
            item = result['item']
            
            # 检查是否已存在相同的新闻
            existing_news = News.query.get(item['contentId'])
            if existing_news:
                continue  # 跳过重复记录
            
            # 转换日期格式
            publish_time = item['date']
            if publish_time:
                try:
                    if isinstance(publish_time, str):
                        # 处理不同的日期格式
                        if len(publish_time) > 19:
                            publish_time = publish_time[:19]
                        publish_time = datetime.datetime.strptime(publish_time, '%Y-%m-%d %H:%M:%S')
                except ValueError:
                    publish_time = None
            
            # 创建新闻对象
            news = News(
                contentId=item['contentId'],
                title=item['title'],
                url=item['url'],
                content=item['content'],
                date=publish_time,
                publish=item['publish'],
                editor=item['editor']
            )
            
            # 存储到数据库
            db.session.add(news)
            db.session.commit()
            
        except Exception as e:
            print(f"处理爬虫结果失败: {e}")
            db.session.rollback()

def start_crawl():
    """启动爬虫任务"""
    try:
        # 创建队列用于传递结果
        results_queue = Queue()
        
        # 创建并启动爬虫进程
        spider_process = Process(target=run_spider, args=(results_queue,))
        spider_process.start()
        
        # 处理爬虫结果
        process_spider_results(results_queue)
        
        # 等待爬虫进程完成
        spider_process.join()
        
        return True, "爬虫任务已完成"
    except Exception as e:
        return False, f"爬虫启动失败: {str(e)}"

if __name__ == "__main__":
    # 直接运行时的测试代码
    success, message = start_crawl()
    print(f"爬虫执行结果: {success}, {message}")