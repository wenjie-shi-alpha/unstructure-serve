# 课程实验 · 源码版本对照

[历史快照](https://github.com/tiangong-ai/unstructure-serve/tree/4e58105bdabcefb22f5590926f991e77fe75ca10)保留原始提交。题目指定的截止日为 2024-10-31。该仓库在截止日之前没有可核验的提交。

2024 年 11 月 30 日的快照包含服务框架、鉴权与健康检查。[旧仓库的 PDF 解析函数](https://github.com/tiangong-ai/unstructure/blob/5fa66fbafd9a9376458340dac0ce31beafe5bcb8/src/esg/tools/unstructure_pdf.py) 在 9 月已有记录。服务版在 [12 月 1 日](https://github.com/tiangong-ai/unstructure-serve/commit/3ce3fd6) 才出现 PDF 解析提交。

本分支基于 [2025 年源代码](https://github.com/tiangong-ai/unstructure-serve/tree/2facb1fd885b43e842c08024502e67b37e140fce) 复现课程材料，保留该版本实际使用的依赖和模型。复现提交时间不代表历史开发完成时间。

在完整克隆的仓库根目录运行 `python course/verify.py` 可离线核对原始提交、截止日前的提交数和复现改动。请保留完整 Git 历史。
