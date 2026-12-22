# 2024 技术栈兼容实验

目标环境日期为 2024-10-31（北京时间）。这是基于后续代码的回移实现，提交日期按实际操作记录。目录独立运行，仓库根目录的部署配置不变。timeline.json 列出按发布日期筛选的直接依赖，不包含传递依赖的历史锁定。

## 本地运行

在此目录用 Python 3.12 的独立虚拟环境执行下列命令。启动前在环境变量中设置 FASTAPI_BEARER_TOKEN，使用 Bearer 请求头及名为 file 的文件字段。

~~~sh
python -m pip install -r requirements.txt
python test_compat.py
python -m uvicorn src.main:app --host 127.0.0.1 --port 7778
~~~

POST /pdf 或 /mineru 返回文本及页码，/mineru_sci 过滤文献等章节，/ppt 提取 PPTX 文本、表格和备注。这里保留原接口名称，底层使用 PyMuPDF 的版面块和表格识别，不包含 GPU 解析器。纯扫描件需额外的视觉转录。

默认关闭外部处理。只有在文件允许发送给配置的服务时才设置 ENABLE_EXTERNAL_SERVICES=1。/mineru_with_images 提取图像并附加说明，/omniai 逐页转录。VISION_PROVIDER_CHOICES 可限定 openai、gemini、vllm 的可用列表，分别以 OPENAI_API_KEY、GOOGLE_API_KEY、VLLM_BASE_URL 和 VLLM_API_KEY 配置。历史模型可能已下线。/archive 使用 MinIO，/index 连接 Weaviate。测试中的图片描述和数据库响应使用替身，未验证真实云端调用。
