# 源码清单兼容修订版

兼容截止日为 2024-10-31。本目录是后续重构版本，提交日期以 Git 记录为准。行号索引对应配套 PDF。

doc   截止 2024-10-31  38 页  1940 行
使用 Google Generative AI、Gemini 1.5 Flash、Qwen2-VL 和旧版 Weaviate 接口。以 PyMuPDF 与 Tesseract 实现本地解析，用 OpenAI 客户端逐页转录，保留该截止日前已有的 gpt-4o-mini。
Windows x64 Python 3.12 环境下运行 python -m pip install -r requirements.lock。启用 OCR 请在启动前把 TESSDATA_PREFIX 设为语言文件目录。中文需 chi_sim.traineddata，英文需 eng.traineddata，需另行安装。默认读取文本层，扫描件传 backend="ocr"。OCR 输出纯文本，无 GPU 公式识别及表格结构还原。
