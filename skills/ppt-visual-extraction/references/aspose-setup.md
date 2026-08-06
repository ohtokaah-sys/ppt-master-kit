# Aspose.Slides for Python 部署指南

## 安装依赖

### Ubuntu 24.04

```bash
# 1. 安装 libgdiplus（必需 - System.Drawing 后端）
sudo apt-get install -y libgdiplus

# 2. 安装 libssl1.1（Ubuntu 24.04 不自带——Aspose .NET 运行时需要）
wget http://archive.ubuntu.com/ubuntu/pool/main/o/openssl/libssl1.1_1.1.1f-1ubuntu2_amd64.deb
sudo dpkg -i libssl1.1_1.1.1f-1ubuntu2_amd64.deb

# 3. 安装 Python 包
pip install aspose-slides
```

### 环境变量

**必需**：`DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=1`

不加此变量 → `Couldn't find a valid ICU package installed on the system` → 进程 abort。

## API 速查

```python
import aspose.slides as slides
import aspose.pydrawing as dr

prs = slides.Presentation('input.pptx')
total = len(prs.slides)          # 页数
sz = prs.slide_size.size         # SizeF(width, height)

# 渲染单页
w = int(sz.width * 150 / 72)     # 150 DPI
h = int(sz.height * 150 / 72)
img = prs.slides[i].get_image(dr.Size(w, h))
img.save('output.png')
```

## 已验证结果

- 18页 PPTX 全量导出：18/18，零丢失
- 嵌入图片（人物头像、信息图）真实渲染，非占位符
- 渲染速度：~3-5s/页（$HOST, 150dpi）
- 文件大小：2000x1125 PNG, 300KB-1.9MB/页

## ⚠️ 已知问题

- **试用版水印**："Evaluation only. Created with Aspose.Slides for Python via .NET 26.6." 出现在渲染输出中
- **许可证**：需商业 license 或试用 license 文件（`.lic`）通过 `License.SetLicense()` 加载
- **降级策略**：若 Aspose 不可用 → 回退 LibreOffice + pptx_splitter 逐页方案（已知嵌入图片丢失风险）
