FROM python:3.12-slim

WORKDIR /app

# 依赖单独分层，利用构建缓存
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# 容器内数据库目录
RUN mkdir -p db
EXPOSE 8000

# 容器场景默认不强制登录；如需开启设置 ENABLE_AUTH=1
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]
