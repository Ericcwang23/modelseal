# ModelSeal

开源的 LLM 指纹验证工具。基于一个简单发现：只需要一个输出 token，就足以区分不同的语言模型。

## 要解决的问题

当你通过 API 聚合器或中间商调用 LLM 时，你怎么知道回答你的是不是他们声称的那个模型？ModelSeal 解决的就是这个问题——它问 LLM 一些极简单的问题，比如“说一个 1 到 100 之间的随机数”，只记录回答的第一个 token。每个模型对这些问题的回答分布都不一样，这种分布很难伪造。

这套方法来自论文 “One Token Is Enough”（Bruckner, 2026）。论文在 OpenRouter 上测试了 165 个模型，发了 326,047 次请求，等错误率 7.3%。ModelSeal 把这个协议实现成了一个可以本地运行的桌面工具。

## 原理

ModelSeal 用 4 种语言（英语、俄语、中文、阿拉伯语）和 10 种任务类型向 LLM 发送探测请求——随机数、字母、颜色、动物、城市、硬币正反面等等。每种语言和任务的组合是一个“探测单元”，一共 40 个单元，每个采样 30 次，据此构建模型回答的实证分布。然后用 Jensen-Shannon 散度衡量这个分布与参考指纹之间的距离。同一个模型：距离小；不同模型：距离大。这个差距就是验证的基础。

工具内置了 170 个模型的参考指纹，数据从论文在 Zenodo 上的开源数据集提取。

## 用法

ModelSeal 的设计目标是作为独立桌面应用运行——双击 exe，填入 API 地址和密钥，执行验证即可，不需要安装 Python 或 Node.js。桌面版本正在开发中。

如果你喜欢命令行，Python 核心库可以单独使用：

	pip install modelseal
	modelseal verify --base-url https://api.openai.com/v1 --model gpt-4o

API 密钥和 endpoint 都由你自己提供，ModelSeal 不会存储或转发你的凭据。

## 项目结构

Python 核心库（`modelseal/`）负责探测定义、采集、归一化、指纹计算和验证，可以脱离桌面应用单独导入和脚本化调用。FastAPI 边车（`modelseal/api/`）把核心能力通过本地 HTTP 服务暴露出去。桌面应用（`apps/desktop/`）是 Tauri 2 + React 前端，负责与边车通信、渲染探测矩阵和结果、配置 endpoint、查看验证报告。

## 引用

如果这个工具对你的工作有帮助，请引用原始论文：

	Bruckner, T. (2026). One Token Is Enough: Fingerprinting and Verifying Large Language Models from Single-Token Output Distributions. arXiv:2607.10252. https://arxiv.org/abs/2607.10252

论文的开源数据和代码也可以在这里找到：

- 数据：https://doi.org/10.5281/zenodo.21278557
- 代码：https://doi.org/10.5281/zenodo.21278793

## 许可证

MIT，详见 [LICENSE](LICENSE)。
