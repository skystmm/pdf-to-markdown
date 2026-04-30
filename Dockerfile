FROM python:3.11-slim

# 安装系统级依赖
RUN apt-get update && apt-get install -y \
    tesseract-ocr \
    tesseract-ocr-chi-sim \
    tesseract-ocr-eng \
    poppler-utils \
    && rm -rf /var/lib/apt/lists/*

# 设置工作目录
WORKDIR /app

# 复制工具代码
COPY pdf_to_markdown.py .
COPY requirements.txt .

# 安装 Python 依赖
RUN pip install --no-cache-dir -r requirements.txt

# 默认命令
ENTRYPOINT ["python", "pdf_to_markdown.py"]
