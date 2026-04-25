# 微博舆情管理平台 - LLM总结与政策指导模块
import json
import requests

class LLMSummarizer:
    """基于豆包大模型的舆情总结与政策指导"""
    
    def __init__(self, config: dict, callback=None):
        self.model_name = config['llm']['model_name']
        self.base_url = config['llm']['base_url']
        self.api_key = config['llm']['api_key']
        self.callback = callback
    
    def _log(self, msg):
        if self.callback:
            self.callback(msg)
    
    def generate_report(self, posts, summary, keyword):
        """
        生成完整的舆情分析报告和政策指导
        """
        # 准备上下文
        sentiment_dist = summary.get('sentiment_distribution', {})
        opinion_dist = summary.get('opinion_distribution', {})
        total = summary.get('total', 0)
        
        # 选取代表性帖子(正面、负面各取3条)
        positive_posts = [p for p in posts if p.get('sentiment') == '正面'][:3]
        negative_posts = [p for p in posts if p.get('sentiment') == '负面'][:3]
        neutral_posts = [p for p in posts if p.get('sentiment') == '中性'][:3]
        
        context = f"""
## 舆情关键词: {keyword}

### 数据概览
- 总帖子数: {total}
- 情感分布: {json.dumps(sentiment_dist, ensure_ascii=False)}
- 舆情类型分布: {json.dumps(opinion_dist, ensure_ascii=False)}

### 代表性正面帖子
{self._format_posts(positive_posts)}

### 代表性负面帖子
{self._format_posts(negative_posts)}

### 代表性中性帖子
{self._format_posts(neutral_posts)}
"""
        
        prompt = f"""你是一位资深的舆情分析专家和政策顾问。基于以下微博舆情数据，请生成一份完整的分析报告。

{context}

请按照以下格式输出：

## 一、舆情概述
（用2-3段话概括当前舆情态势、主要关注点和舆论走向）

## 二、情感分析总结
（分析正、中、负面情感的深层原因和趋势）

## 三、核心舆情风险点
（列出3-5个关键风险点，每个风险点包含：风险描述、影响范围、紧急程度）

## 四、政策建议与应对指导
（针对每个风险点给出具体可操作的政策建议和应对措施）

## 五、舆论引导策略
（提出正面宣传和舆论引导的具体方案）

## 六、后续监测建议
（建议重点关注的方向和关键词）
"""
        
        self._log("正在调用豆包大模型生成报告...")
        
        try:
            # 使用OpenAI兼容接口
            result = self._call_llm(prompt)
            self._log("报告生成完成！")
            return result
        except Exception as e:
            self._log(f"LLM调用失败: {str(e)[:100]}")
            return f"报告生成失败: {str(e)}"
    
    def _format_posts(self, posts):
        """格式化帖子列表"""
        lines = []
        for i, p in enumerate(posts, 1):
            lines.append(f"{i}. [{p.get('created_at', '未知时间')}] {p.get('user', '匿名')}: {p.get('text', '')[:100]}")
            lines.append(f"   转发{p.get('reposts_count',0)} 评论{p.get('comments_count',0)} 点赞{p.get('attitudes_count',0)}")
        return '\n'.join(lines) if lines else '暂无数据'
    
    def _call_llm(self, prompt):
        """调用LLM API"""
        url = f"{self.base_url}/chat/completions"
        
        headers = {
            'Content-Type': 'application/json',
            'Authorization': f'Bearer {self.api_key}',
        }
        
        payload = {
            'model': self.model_name,
            'messages': [
                {'role': 'system', 'content': '你是一位资深的舆情分析专家和政策顾问，擅长从海量社交媒体数据中提炼核心观点，评估风险，并给出专业可操作的政策建议。'},
                {'role': 'user', 'content': prompt}
            ],
            'temperature': 0.7,
            'max_tokens': 4096,
        }
        
        resp = requests.post(url, headers=headers, json=payload, timeout=120)
        
        if resp.status_code == 200:
            data = resp.json()
            return data['choices'][0]['message']['content']
        else:
            raise Exception(f"LLM API错误: {resp.status_code} - {resp.text[:200]}")
