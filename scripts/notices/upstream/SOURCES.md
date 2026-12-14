# 随包许可文本的补充来源

多数文本随 npm 包、Python wheel、Cargo crate 或编译工具链提供。下列文本来自对应项目，便于离线构建。可通过 `manifest.json` 中的 SHA-256 在 `texts/` 查找原文。

<!-- prettier-ignore -->
| 组件 | 对应来源 |
| --- | --- |
| alloc-stdlib 0.3.0 | [Dropbox 仓库根目录的许可](https://github.com/dropbox/rust-alloc-no-stdlib/blob/0a81fd6928ea3b33c8cd484aa4575d50ffb98012/LICENSE) |
| selectors 0.41.0 | [上游源码](https://github.com/servo/stylo/tree/34d25f741765a0bdb894f8271852e633299352d8/selectors) 声明 MPL-2.0。附 [Mozilla 发布的标准文本](https://www.mozilla.org/media/MPL/2.0/index.815ca599c9df.txt)，去除一处行尾空格。 |
| webview2-com 和 webview2-com-sys 0.39.1 | [WebView2 Rust 接口项目许可](https://github.com/wravery/webview2-rs/blob/edc2caf886175ccaebe86078c9cfe1ae2a187328/LICENSE) |
| webview2-com-macros 0.8.1 | [对应源版本的许可](https://github.com/wravery/webview2-rs/blob/dffa41a8a46d3f5565eefbff2de57d38d399f158/LICENSE) |
| @vue/devtools-api 6.6.4 | [Vue Devtools v6.6.4 项目许可](https://github.com/vuejs/vue-devtools/blob/v6.6.4/LICENSE) |
| tr46 0.0.3 | 安装包声明 MIT。附 [Sebastian Mayr 的项目许可](https://github.com/jsdom/tr46/blob/feff5a1db5fbae23242c15efa4e64f71c9750af0/LICENSE.md)。 |
| @napi-rs/canvas-win32-x64-msvc | 同一版本的 `@napi-rs/canvas` 随包 MIT 文本。 |
| OCR 中文、英文识别数据 | 两个 `*.traineddata.gz` 与[上游发布的 4.0.0_best_int 文件](https://github.com/naptha/tessdata/tree/806cd9adc8c6e8abc11c782db1818c990576bebc/4.0.0_best_int)逐字节吻合，附[数据许可](https://github.com/naptha/tessdata/blob/806cd9adc8c6e8abc11c782db1818c990576bebc/LICENSE)。 |

## OCR 语言数据的构建来源

[简体中文包 1.0.0](https://www.npmjs.com/package/@tesseract.js-data/chi_sim/v/1.0.0) 与[英文包 1.0.0](https://www.npmjs.com/package/@tesseract.js-data/eng/v/1.0.0) 的 npm 元数据均声明 MIT，包内均未附独立的 MIT 文本。构建仅复制两包中 `4.0.0_best_int/` 目录下的语言数据。两个包的 `index.js`、说明文件和另一套语言数据均未分发。

`manifest.json` 中的 `asset.sha256` 对应实际随包语言文件，`asset.build_source` 保留来源包名、版本、npm 完整性值、包内文件名、MIT 声明和未附许可文本的标记。语言数据条目附上表所列上游的 Apache-2.0 原文。OCR 引擎 `tesseract.js` 和 `tesseract.js-core` 单独按运行时依赖列出。
