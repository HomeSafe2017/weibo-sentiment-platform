# 微博舆情管理平台 - 语义分析与情感分类模块
import requests
import json
import numpy as np
from typing import List, Dict, Tuple

class SentimentAnalyzer:
    """基于SiliconFlow Embeddings的语义情感分析"""
    
    def __init__(self, config: dict, callback=None):
        self.api_key = config['siliconflow']['api_key']
        self.base_url = config['siliconflow']['base_url']
        self.model = config['siliconflow']['model']
        self.dimensions = config['siliconflow'].get('dimensions', 1024)
        self.sentiment_categories = config['sentiment']['categories']
        self.opinion_types = config['sentiment']['opinion_types']
        self.callback = callback
    
    def _log(self, msg):
        if self.callback:
            self.callback(msg)
    
    def get_embeddings(self, texts: List[str], batch_size=20) -> List[List[float]]:
        """调用SiliconFlow API获取文本embedding向量"""
        all_embeddings = []
        total = len(texts)
        
        for i in range(0, total, batch_size):
            batch = texts[i:i+batch_size]
            self._log(f"生成嵌入向量: {min(i+batch_size, total)}/{total}")
            
            try:
                resp = requests.post(
                    self.base_url,
                    headers={
                        'Authorization': f'Bearer {self.api_key}',
                        'Content-Type': 'application/json',
                    },
                    json={
                        'model': self.model,
                        'input': batch,
                        'encoding_format': 'float',
                    },
                    timeout=60
                )
                
                if resp.status_code == 200:
                    data = resp.json()
                    # 按index排序
                    sorted_data = sorted(data['data'], key=lambda x: x['index'])
                    for item in sorted_data:
                        all_embeddings.append(item['embedding'])
                else:
                    self._log(f"Embedding API错误: {resp.status_code} - {resp.text[:100]}")
                    # 降级：用零向量代替
                    for _ in batch:
                        all_embeddings.append([0.0] * self.dimensions)
            except Exception as e:
                self._log(f"Embedding请求异常: {str(e)[:50]}")
                for _ in batch:
                    all_embeddings.append([0.0] * self.dimensions)
        
        return all_embeddings
    
    def _cosine_similarity(self, a: List[float], b: List[float]) -> float:
        """计算余弦相似度"""
        a_arr = np.array(a)
        b_arr = np.array(b)
        norm_a = np.linalg.norm(a_arr)
        norm_b = np.linalg.norm(b_arr)
        if norm_a == 0 or norm_b == 0:
            return 0.0
        return float(np.dot(a_arr, b_arr) / (norm_a * norm_b))
    
    def analyze_posts(self, posts: List[Dict]) -> Dict:
        """
        对帖子列表进行完整的情感和舆情分析
        返回: {posts: 带标签的帖子, summary: 汇总统计}
        """
        if not posts:
            return {'posts': [], 'summary': {}}
        
        self._log("正在提取帖子文本...")
        texts = [p['text'] for p in posts]
        
        # 1. 获取帖子embeddings
        self._log("正在调用SiliconFlow Embedding API...")
        post_embeddings = self.get_embeddings(texts)
        
        # 2. 获取情感类别embeddings
        self._log("正在生成情感类别向量...")
        sentiment_embeddings = self.get_embeddings(self.sentiment_categories)
        
        # 3. 获取舆情类型embeddings
        self._log("正在生成舆情类型向量...")
        opinion_embeddings = self.get_embeddings(self.opinion_types)
        
        # 4. 分类每条帖子
        self._log("正在分类情感与舆情类型...")
        labeled_posts = []
        sentiment_counts = {s: 0 for s in self.sentiment_categories}
        opinion_counts = {o: 0 for o in self.opinion_types}
        
        for i, post in enumerate(posts):
            emb = post_embeddings[i]
            
            # 情感分类 - 通过余弦相似度
            sentiment_scores = {}
            for j, cat in enumerate(self.sentiment_categories):
                if j < len(sentiment_embeddings):
                    sentiment_scores[cat] = self._cosine_similarity(emb, sentiment_embeddings[j])
                else:
                    sentiment_scores[cat] = 0.0
            
            sentiment = max(sentiment_scores, key=sentiment_scores.get)
            sentiment_counts[sentiment] += 1
            
            # 舆情类型分类
            opinion_scores = {}
            for j, opt in enumerate(self.opinion_types):
                if j < len(opinion_embeddings):
                    opinion_scores[opt] = self._cosine_similarity(emb, opinion_embeddings[j])
                else:
                    opinion_scores[opt] = 0.0
            
            opinion = max(opinion_scores, key=opinion_scores.get)
            opinion_counts[opinion] += 1
            
            labeled_post = post.copy()
            labeled_post['sentiment'] = sentiment
            labeled_post['sentiment_scores'] = sentiment_scores
            labeled_post['opinion_type'] = opinion
            labeled_post['opinion_scores'] = opinion_scores
            labeled_posts.append(labeled_post)
        
        # 5. 生成汇总
        total = len(labeled_posts)
        summary = {
            'total': total,
            'sentiment_distribution': {k: round(v/total*100, 1) if total > 0 else 0 for k, v in sentiment_counts.items()},
            'opinion_distribution': {k: round(v/total*100, 1) if total > 0 else 0 for k, v in opinion_counts.items()},
            'sentiment_counts': sentiment_counts,
            'opinion_counts': opinion_counts,
        }
        
        # 6. 计算各舆情维度的情感分布(用于雷达图)
        radar_data = {}
        for opt in self.opinion_types:
            opt_posts = [p for p in labeled_posts if p['opinion_type'] == opt]
            if opt_posts:
                opt_sentiment = {s: 0 for s in self.sentiment_categories}
                for p in opt_posts:
                    opt_sentiment[p['sentiment']] += 1
                radar_data[opt] = {k: round(v/len(opt_posts)*100, 1) for k, v in opt_sentiment.items()}
            else:
                radar_data[opt] = {s: 0 for s in self.sentiment_categories}
        summary['radar_data'] = radar_data
        
        # 7. 生成时间趋势数据
        trend_data = self._generate_trend(labeled_posts)
        summary['trend_data'] = trend_data
        
        # 8. 热度排名
        hot_posts = sorted(labeled_posts, key=lambda x: x.get('reposts_count', 0) + x.get('comments_count', 0), reverse=True)[:10]
        summary['hot_posts'] = hot_posts
        
        self._log("语义分析完成！")
        return {'posts': labeled_posts, 'summary': summary}
    
    def _generate_trend(self, posts: List[Dict]) -> Dict:
        """生成时间趋势数据"""
        from collections import defaultdict
        
        daily_sentiment = defaultdict(lambda: {s: 0 for s in self.sentiment_categories})
        
        for p in posts:
            date_str = p.get('created_at', '')
            # 尝试提取日期
            if len(date_str) >= 10:
                date_key = date_str[:10]
            else:
                date_key = '未知日期'
            if p['sentiment'] in daily_sentiment[date_key]:
                daily_sentiment[date_key][p['sentiment']] += 1
        
        # 排序
        sorted_dates = sorted(daily_sentiment.keys())
        
        return {
            'dates': sorted_dates,
            'data': {s: [daily_sentiment[d][s] for d in sorted_dates] for s in self.sentiment_categories}
        }
