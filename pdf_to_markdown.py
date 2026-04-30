#!/usr/bin/env python3
"""
PDF to Markdown 转换工具

支持:
- 普通文本 PDF (pymupdf4llm)
- 扫描版 PDF OCR (marker-pdf)
- 自动检测 PDF 类型
- 批量处理
- 进度显示

用法:
    python pdf_to_markdown.py input.pdf                           # 单文件转换
    python pdf_to_markdown.py input.pdf -o output.md               # 指定输出文件
    python pdf_to_markdown.py input.pdf --ocr                      # 强制使用 OCR
    python pdf_to_markdown.py input.pdf --pages 0-4                # 指定页面范围
    python pdf_to_markdown.py input.pdf --extract-images ./imgs/   # 提取图片
    python pdf_to_markdown.py ./folder/*.pdf                       # 批量处理
    python pdf_to_markdown.py --check                              # 检查依赖
"""

import sys
import os
import json
import argparse
import time
from pathlib import Path
from typing import Optional, List, Dict, Any

# ---------------------------------------------------------------------------
# 依赖检查
# ---------------------------------------------------------------------------

def check_dependencies(ocr_mode: bool = False) -> Dict[str, bool]:
    """检查所需依赖是否已安装"""
    status = {}
    
    # 检查 pymupdf
    try:
        import pymupdf
        status["pymupdf"] = True
    except ImportError:
        status["pymupdf"] = False
    
    # 检查 pymupdf4llm
    try:
        import pymupdf4llm
        status["pymupdf4llm"] = True
    except ImportError:
        status["pymupdf4llm"] = False
    
    # 检查 marker-pdf (OCR 模式)
    if ocr_mode:
        try:
            from marker.converters.pdf import PdfConverter
            status["marker-pdf"] = True
        except ImportError:
            status["marker-pdf"] = False
    
    # 检查 Tesseract (兜底 OCR 模式)
    if ocr_mode:
        try:
            import pytesseract
            # 尝试获取版本以确认系统二进制是否可用
            pytesseract.get_tesseract_version()
            status["tesseract"] = True
        except Exception:
            status["tesseract"] = False
            
        try:
            from pdf2image import convert_from_path
            status["pdf2image"] = True
        except ImportError:
            status["pdf2image"] = False
    
    return status


def print_dependency_status():
    """打印依赖状态和安装建议"""
    status = check_dependencies(ocr_mode=True)
    
    print("PDF to Markdown - 依赖状态")
    print("=" * 50)
    
    for pkg, installed in status.items():
        icon = "✅" if installed else "❌"
        print(f"  {icon} {pkg}")
    
    print()
    
    if not status["pymupdf"] or not status["pymupdf4llm"]:
        print("安装基础依赖:")
        print("  pip install pymupdf pymupdf4llm")
        print()
    
    if not status.get("marker-pdf", False):
        print("安装 OCR 依赖 (推荐 - 高质量):")
        print("  pip install marker-pdf")
        print("  注意: 需要 ~3-5GB 磁盘空间 (PyTorch + 模型)")
        print()
        
        if not status.get("tesseract", False) or not status.get("pdf2image", False):
            print("安装 OCR 依赖 (兜底 - 速度快):")
            print("  pip install pytesseract pdf2image")
            print("  系统依赖: sudo apt install tesseract-ocr tesseract-ocr-chi-sim poppler-utils")
            print()
    
    # 磁盘空间检查
    _, _, free = os.statvfs("/").f_frsize, os.statvfs("/").f_blocks, os.statvfs("/").f_bfree
    free_gb = (free * os.statvfs("/").f_frsize) / (1024**3)
    print(f"可用磁盘空间: {free_gb:.1f} GB")


# ---------------------------------------------------------------------------
# PDF 类型检测
# ---------------------------------------------------------------------------

def is_scanned_pdf(path: str) -> bool:
    """
    检测 PDF 是否为扫描版 (图片型)
    
    通过检查页面是否包含文本来判断。
    如果大部分页面没有文本，则认为是扫描版。
    """
    import pymupdf
    
    doc = pymupdf.open(path)
    if len(doc) == 0:
        return False
    
    text_pages = 0
    check_pages = min(5, len(doc))  # 检查前 5 页
    
    for i in range(check_pages):
        page = doc[i]
        text = page.get_text().strip()
        if len(text) > 50:  # 至少 50 个字符才认为有文本
            text_pages += 1
    
    doc.close()
    
    # 如果少于 60% 的页面有文本，认为是扫描版
    return (text_pages / check_pages) < 0.6


# ---------------------------------------------------------------------------
# 提取方法 1: pymupdf4llm (轻量快速)
# ---------------------------------------------------------------------------

def extract_with_pymupdf(
    path: str,
    pages: Optional[List[int]] = None,
    extract_images: Optional[str] = None,
) -> str:
    """
    使用 pymupdf4llm 提取 Markdown
    
    Args:
        path: PDF 文件路径
        pages: 要提取的页面列表 (None = 全部)
        extract_images: 提取图片的目录 (None = 不提取)
    
    Returns:
        Markdown 文本
    """
    import pymupdf4llm
    
    md_text = pymupdf4llm.to_markdown(
        path,
        pages=pages,
        write_images=extract_images is not None,
        image_path=extract_images or "",
        image_format="png",
    )
    
    return md_text


# ---------------------------------------------------------------------------
# 提取方法 2: marker-pdf (OCR, 高质量)
# ---------------------------------------------------------------------------

def extract_with_marker(
    path: str,
    output_dir: Optional[str] = None,
    use_llm: bool = False,
) -> str:
    """
    使用 marker-pdf 提取 Markdown (OCR 模式)
    
    Args:
        path: PDF 文件路径
        output_dir: 输出目录 (包含图片和中间文件)
        use_llm: 是否使用 LLM 提升准确率
    
    Returns:
        Markdown 文本
    """
    from marker.converters.pdf import PdfConverter
    from marker.models import create_model_dict
    from marker.config.parser import ConfigParser
    
    # 配置
    config_parser = ConfigParser({
        "output_format": "markdown",
        "use_llm": use_llm,
    })
    config_dict = config_parser.generate_config_dict()
    
    # 创建转换器
    converter = PdfConverter(
        artifact_dict=create_model_dict(),
        config=config_dict,
    )
    
    # 转换
    result = converter(path)
    
    # 保存图片 (如果有)
    if output_dir:
        Path(output_dir).mkdir(parents=True, exist_ok=True)
        if hasattr(result, 'images'):
            for name, img in result.images.items():
                img.save(os.path.join(output_dir, name))
    
    return result.markdown


# ---------------------------------------------------------------------------
# 提取方法 3: Tesseract OCR (兜底方案)
# ---------------------------------------------------------------------------

def extract_with_tesseract(
    path: str,
    output_dir: Optional[str] = None,
    lang: str = "chi_sim",
    dpi: int = 300,
) -> str:
    """
    使用 Tesseract OCR 提取 Markdown (兜底模式)
    速度较快，但版面分析能力弱于 marker。
    
    Args:
        path: PDF 文件路径
        output_dir: 输出目录 (保存图片)
        lang: OCR 语言 (chi_sim, eng, etc.)
        dpi: 图像分辨率 (默认 300)
    
    Returns:
        Markdown 文本
    """
    import pytesseract
    from pdf2image import convert_from_path
    import logging
    
    logger = logging.getLogger(__name__)
    logger.info(f"开始 Tesseract OCR 提取 (语言: {lang}, DPI: {dpi})")
    
    # 1. PDF 转图片
    if not os.path.exists(path):
        raise FileNotFoundError(f"文件不存在: {path}")
        
    images = convert_from_path(path, dpi=dpi)
    if not images:
        raise ValueError("无法从 PDF 中提取图像")
    
    md_parts = []
    
    # 保存输出目录图片
    if output_dir:
        Path(output_dir).mkdir(parents=True, exist_ok=True)
        
    for i, image in enumerate(images):
        logger.info(f"OCR 处理第 {i+1}/{len(images)} 页...")
        
        # 2. 执行 OCR
        text = pytesseract.image_to_string(image, lang=lang)
        
        # 3. 构造 Markdown 格式
        if text.strip():
            md_parts.append(f"\n--- Page {i+1} ---\n\n{text}\n")
        
        # 保存图片 (可选)
        if output_dir:
            img_path = os.path.join(output_dir, f"page_{i+1}.png")
            image.save(img_path)
    
    return "\n".join(md_parts)


# ---------------------------------------------------------------------------
# 主转换流程
# ---------------------------------------------------------------------------

def convert_pdf_to_markdown(
    path: str,
    output_path: Optional[str] = None,
    force_ocr: bool = False,
    pages: Optional[List[int]] = None,
    extract_images: Optional[str] = None,
    verbose: bool = False,
) -> Dict[str, Any]:
    """
    将 PDF 转换为 Markdown
    
    Args:
        path: PDF 文件路径
        output_path: 输出 Markdown 文件路径 (None = 打印到 stdout)
        force_ocr: 强制使用 OCR 模式
        pages: 要提取的页面列表
        extract_images: 提取图片的目录
        verbose: 是否显示详细信息
    
    Returns:
        包含转换结果的字典
    """
    start_time = time.time()
    path = str(path)
    
    if not os.path.exists(path):
        return {"error": f"文件不存在: {path}"}
    
    # 检查基础依赖
    deps = check_dependencies()
    if not deps["pymupdf"] or not deps["pymupdf4llm"]:
        return {
            "error": "缺少依赖: pymupdf 和 pymupdf4llm",
            "install": "pip install pymupdf pymupdf4llm"
        }
    
    # 检测 PDF 类型
    scanned = False
    if not force_ocr:
        try:
            scanned = is_scanned_pdf(path)
        except Exception as e:
            if verbose:
                print(f"警告: 无法检测 PDF 类型，使用默认模式: {e}")
    
    # 选择提取方法
    if force_ocr or scanned:
        if deps.get("marker-pdf", False):
            method = "marker-pdf (OCR)"
        elif deps.get("tesseract", False) and deps.get("pdf2image", False):
            method = "tesseract (OCR)"
            if verbose:
                print("警告: marker-pdf 不可用，使用 Tesseract 兜底")
        else:
            return {
                "error": "OCR 模式需要 marker-pdf 或 tesseract",
                "install": "pip install marker-pdf 或 pip install pytesseract pdf2image"
            }
    else:
        method = "pymupdf4llm"
    
    if verbose:
        pdf_type = "扫描版" if scanned else "文本型"
        print(f"PDF 类型: {pdf_type}")
        print(f"使用方法: {method}")
    
    # 执行转换
    try:
        if method == "marker-pdf (OCR)":
            output_dir = extract_images or str(Path(path).parent / "images")
            md_text = extract_with_marker(
                path,
                output_dir=output_dir,
            )
        elif method == "tesseract (OCR)":
            output_dir = extract_images or str(Path(path).parent / "images")
            md_text = extract_with_tesseract(
                path,
                output_dir=output_dir,
            )
        else:
            md_text = extract_with_pymupdf(
                path,
                pages=pages,
                extract_images=extract_images,
            )
        
        elapsed = time.time() - start_time
        
        # 输出结果
        if output_path:
            Path(output_path).parent.mkdir(parents=True, exist_ok=True)
            with open(output_path, "w", encoding="utf-8") as f:
                f.write(md_text)
            if verbose:
                print(f"已保存: {output_path}")
        else:
            print(md_text)
        
        # 返回结果
        result = {
            "success": True,
            "method": method,
            "pdf_type": "scanned" if scanned else "text",
            "pages_processed": len(pages) if pages else _get_page_count(path),
            "elapsed_seconds": round(elapsed, 2),
            "output_size_bytes": len(md_text.encode("utf-8")),
            "output_path": output_path,
        }
        
        return result
        
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "method": method,
        }


def _get_page_count(path: str) -> int:
    """获取 PDF 页数"""
    import pymupdf
    doc = pymupdf.open(path)
    count = len(doc)
    doc.close()
    return count


# ---------------------------------------------------------------------------
# 批量处理
# ---------------------------------------------------------------------------

def batch_convert(
    paths: List[str],
    output_dir: str = None,
    force_ocr: bool = False,
    extract_images: bool = False,
    verbose: bool = False,
) -> List[Dict[str, Any]]:
    """
    批量转换 PDF 文件
    
    Args:
        paths: PDF 文件路径列表
        output_dir: 输出目录 (默认: 与源文件同目录)
        force_ocr: 强制使用 OCR
        extract_images: 是否提取图片
        verbose: 显示详细信息
    
    Returns:
        转换结果列表
    """
    results = []
    total = len(paths)
    
    for i, path in enumerate(paths, 1):
        if verbose:
            print(f"\n[{i}/{total}] 处理: {path}")
        
        # 生成输出路径
        if output_dir:
            base_name = Path(path).stem
            out_path = os.path.join(output_dir, f"{base_name}.md")
            img_dir = os.path.join(output_dir, f"{base_name}_images") if extract_images else None
        else:
            out_path = str(Path(path).with_suffix(".md"))
            img_dir = str(Path(path).parent / f"{Path(path).stem}_images") if extract_images else None
        
        result = convert_pdf_to_markdown(
            path=path,
            output_path=out_path,
            force_ocr=force_ocr,
            extract_images=img_dir,
            verbose=verbose,
        )
        
        result["source"] = path
        results.append(result)
    
    return results


# ---------------------------------------------------------------------------
# 命令行接口
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="PDF to Markdown 转换工具",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python pdf_to_markdown.py report.pdf                           # 单文件转换
  python pdf_to_markdown.py report.pdf -o output.md               # 指定输出
  python pdf_to_markdown.py report.pdf --ocr                      # 强制 OCR
  python pdf_to_markdown.py report.pdf --pages 0-4                # 页面范围
  python pdf_to_markdown.py report.pdf --extract-images ./imgs/   # 提取图片
  python pdf_to_markdown.py ./folder/*.pdf -o ./output/           # 批量处理
  python pdf_to_markdown.py --check                               # 检查依赖
        """,
    )
    
    parser.add_argument("files", nargs="*", help="PDF 文件路径")
    parser.add_argument("-o", "--output", help="输出文件路径或目录")
    parser.add_argument("--ocr", action="store_true", help="强制使用 OCR 模式")
    parser.add_argument("--pages", help="页面范围，如 0-4 或 1,3,5")
    parser.add_argument("--extract-images", help="提取图片的目录")
    parser.add_argument("--json", action="store_true", help="输出 JSON 格式结果")
    parser.add_argument("--check", action="store_true", help="检查依赖状态")
    parser.add_argument("-v", "--verbose", action="store_true", help="显示详细信息")
    
    args = parser.parse_args()
    
    # 检查依赖
    if args.check:
        print_dependency_status()
        return
    
    # 验证输入
    if not args.files:
        parser.print_help()
        return
    
    # 解析页面范围
    pages = None
    if args.pages:
        pages = []
        for part in args.pages.split(","):
            if "-" in part:
                start, end = part.split("-")
                pages.extend(range(int(start), int(end) + 1))
            else:
                pages.append(int(part))
    
    # 批量或单文件处理
    if len(args.files) > 1 or (args.output and args.files[0].endswith("/")):
        # 批量模式
        results = batch_convert(
            paths=args.files,
            output_dir=args.output,
            force_ocr=args.ocr,
            extract_images=args.extract_images is not None,
            verbose=args.verbose,
        )
        
        if args.json:
            print(json.dumps(results, indent=2, ensure_ascii=False))
        else:
            print(f"\n批量转换完成: {len(results)} 个文件")
            for r in results:
                status = "✅" if r.get("success") else "❌"
                print(f"  {status} {r.get('source', '?')}: {r.get('method', 'N/A')} ({r.get('elapsed_seconds', '?')}s)")
    else:
        # 单文件模式
        result = convert_pdf_to_markdown(
            path=args.files[0],
            output_path=args.output,
            force_ocr=args.ocr,
            pages=pages,
            extract_images=args.extract_images,
            verbose=args.verbose,
        )
        
        if args.json:
            print(json.dumps(result, indent=2, ensure_ascii=False))
        elif not args.output:
            # 如果没有指定输出文件且非 JSON 模式，已在 convert 中打印
            pass


if __name__ == "__main__":
    main()
