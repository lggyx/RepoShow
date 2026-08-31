"""RepoShow：将 GitHub 仓库转化为 PPT 演示文稿。

开源两段式链路：
1. 大纲生成 —— 仓库分析结果 -> LLM（OpenAI 兼容接口）-> 结构化大纲 JSON；
2. 渲染     —— python-pptx 按主题模板渲染 .pptx。
"""

__version__ = "0.1.0"
