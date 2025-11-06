import pandas as pd
import numpy as np
import re
from datetime import datetime
from sklearn.preprocessing import StandardScaler, MinMaxScaler

class DataProcessor:
    """数据处理类，提供数据清洗、去重、缺失值处理等功能"""
    
    def __init__(self, data):
        """初始化数据处理器
        
        参数:
        data: pd.DataFrame - 待处理的数据
        """
        self.data = data.copy()
    
    def remove_duplicates(self, subset=None):
        """移除重复记录
        
        参数:
        subset: list - 指定用于判断重复的列，默认使用所有列
        
        返回:
        DataProcessor - 处理后的数据处理器实例
        """
        self.data = self.data.drop_duplicates(subset=subset, keep='first')
        return self
    
    def handle_missing_values(self, strategy='drop', fill_value=None, columns=None):
        """处理缺失值
        
        参数:
        strategy: str - 处理策略，可选值: 'drop' (删除缺失值), 'fill' (填充缺失值)
        fill_value: any - 填充缺失值时使用的值
        columns: list - 指定需要处理的列，默认处理所有列
        
        返回:
        DataProcessor - 处理后的数据处理器实例
        """
        if columns:
            data_subset = self.data[columns]
        else:
            data_subset = self.data
        
        if strategy == 'drop':
            self.data = self.data.dropna(subset=columns)
        elif strategy == 'fill':
            if fill_value is None:
                # 自动填充：数值列用均值，分类列用众数
                for col in data_subset.columns:
                    if np.issubdtype(self.data[col].dtype, np.number):
                        self.data[col] = self.data[col].fillna(self.data[col].mean())
                    else:
                        self.data[col] = self.data[col].fillna(self.data[col].mode().iloc[0])
            else:
                self.data = self.data.fillna(fill_value)
        
        return self
    
    def standardize_data(self, columns):
        """标准化数值数据（均值为0，标准差为1）
        
        参数:
        columns: list - 需要标准化的列
        
        返回:
        DataProcessor - 处理后的数据处理器实例
        """
        scaler = StandardScaler()
        self.data[columns] = scaler.fit_transform(self.data[columns])
        return self
    
    def normalize_data(self, columns):
        """归一化数值数据（范围0-1）
        
        参数:
        columns: list - 需要归一化的列
        
        返回:
        DataProcessor - 处理后的数据处理器实例
        """
        scaler = MinMaxScaler()
        self.data[columns] = scaler.fit_transform(self.data[columns])
        return self
    
    def clean_text(self, column):
        """清洗文本数据
        
        参数:
        column: str - 需要清洗的文本列
        
        返回:
        DataProcessor - 处理后的数据处理器实例
        """
        def clean_text_content(text):
            if not isinstance(text, str):
                return text
            # 移除HTML标签
            text = re.sub(r'<[^>]+>', '', text)
            # 移除特殊字符和标点
            text = re.sub(r'[^\w\s]', '', text)
            # 转换为小写
            text = text.lower()
            # 移除多余空格
            text = re.sub(r'\s+', ' ', text).strip()
            return text
        
        self.data[column] = self.data[column].apply(clean_text_content)
        return self
    
    def parse_dates(self, columns, format='%Y-%m-%d %H:%M:%S'):
        """解析日期数据
        
        参数:
        columns: list - 需要解析的日期列
        format: str - 日期格式
        
        返回:
        DataProcessor - 处理后的数据处理器实例
        """
        for col in columns:
            self.data[col] = pd.to_datetime(self.data[col], format=format, errors='coerce')
        return self
    
    def remove_outliers(self, columns, threshold=3):
        """移除异常值（基于Z-score）
        
        参数:
        columns: list - 需要处理的列
        threshold: float - Z-score阈值，默认3
        
        返回:
        DataProcessor - 处理后的数据处理器实例
        """
        for col in columns:
            z_scores = np.abs((self.data[col] - self.data[col].mean()) / self.data[col].std())
            self.data = self.data[z_scores < threshold]
        return self
    
    def get_processed_data(self):
        """获取处理后的数据
        
        返回:
        pd.DataFrame - 处理后的数据
        """
        return self.data.copy()


def clean_news_data(news_data):
    """清洗新闻数据的具体实现
    
    参数:
    news_data: pd.DataFrame - 原始新闻数据
    
    返回:
    pd.DataFrame - 清洗后的新闻数据
    """
    processor = DataProcessor(news_data)
    
    # 移除重复记录
    cleaned_data = processor.remove_duplicates(subset=['contentId'])
    
    # 处理缺失值
    cleaned_data = cleaned_data.handle_missing_values(
        strategy='fill',
        columns=['title', 'content', 'publish', 'editor']
    )
    
    # 清洗文本数据
    cleaned_data = cleaned_data.clean_text('title')
    cleaned_data = cleaned_data.clean_text('content')
    
    # 解析日期
    cleaned_data = cleaned_data.parse_dates(['date'])
    
    return cleaned_data.get_processed_data()

if __name__ == "__main__":
    # 测试数据处理功能
    test_data = pd.DataFrame({
        'contentId': ['1', '2', '3', '3'],
        'title': ['Test News 1', 'Test News 2', None, 'Test News 3'],
        'content': ['<p>This is test content 1</p>', 'This is test content 2', 'This is test content 3', '<p>This is test content 3</p>'],
        'date': ['2023-01-01 10:00:00', '2023-01-02 11:00:00', '2023-01-03 12:00:00', '2023-01-03 12:00:00'],
        'publish': ['新华网', None, '人民网', '人民网'],
        'editor': ['编辑A', '编辑B', '编辑C', '编辑C']
    })
    
    print("原始数据:")
    print(test_data)
    
    cleaned_data = clean_news_data(test_data)
    
    print("\n清洗后的数据:")
    print(cleaned_data)