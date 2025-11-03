"""
将 PDF 转为纯文本（UTF-8）

用法示例（PowerShell）:
python pdf_to_text.py "谈治国理政第五卷.pdf" -o output.txt

支持的提取后端（按优先顺序尝试）：
- pymupdf (fitz) : 快速且通常效果最好
- pdfminer.six      : 纯文本提取备选
- ocr (pytesseract + pdf2image) : 当 PDF 是扫描件时使用 --ocr 开启

注意：OCR 需要先在系统安装 Tesseract-OCR，可从 https://github.com/tesseract-ocr/tesseract 获取，并确保 tesseract 可执行在 PATH 中。

"""
import argparse
import sys
from pathlib import Path


def extract_with_pymupdf(pdf_path):
    try:
        import fitz  # PyMuPDF
    except Exception as e:
        raise RuntimeError(f"PyMuPDF 未安装或导入失败: {e}")

    text_parts = []
    doc = fitz.open(pdf_path)
    for page in doc:
        # 使用 'text' 提取较干净的文本
        text_parts.append(page.get_text("text"))
    doc.close()
    return "\n".join(text_parts)


def extract_with_pdfminer(pdf_path):
    try:
        from pdfminer.high_level import extract_text
    except Exception as e:
        raise RuntimeError(f"pdfminer.six 未安装或导入失败: {e}")

    return extract_text(pdf_path)


def extract_with_ocr(pdf_path, dpi=300, lang=None):
    # OCR 路径：pdf2image -> PIL images -> pytesseract
    try:
        from pdf2image import convert_from_path
    except Exception as e:
        raise RuntimeError(f"pdf2image 未安装或导入失败: {e}")
    try:
        import pytesseract
    except Exception as e:
        raise RuntimeError(f"pytesseract 未安装或导入失败: {e}")

    images = convert_from_path(pdf_path, dpi=dpi)
    parts = []
    for i, img in enumerate(images):
        parts.append(pytesseract.image_to_string(img, lang=lang))
    return "\n".join(parts)


def main():
    parser = argparse.ArgumentParser(description="将 PDF 文件提取为纯文本（UTF-8）")
    parser.add_argument('pdf', help='输入 PDF 文件路径')
    parser.add_argument('-o', '--output', help='输出文本文件路径，默认与输入同名 .txt', default=None)
    parser.add_argument('--backend', choices=['pymupdf', 'pdfminer', 'ocr', 'auto'], default='auto', help='指定提取后端或使用自动选择')
    parser.add_argument('--ocr-lang', help='OCR 语言（例如 chi_sim, eng），仅对 --backend ocr 或 auto 且识别为扫描件时有效')
    parser.add_argument('--ocr-dpi', type=int, default=300, help='OCR 转换时的 DPI（默认 300）')
    args = parser.parse_args()

    pdf_path = Path(args.pdf)
    if not pdf_path.exists():
        print(f"输入文件不存在: {pdf_path}")
        sys.exit(2)

    output_path = Path(args.output) if args.output else pdf_path.with_suffix('.txt')

    text = None
    errors = []

    backends = [args.backend] if args.backend != 'auto' else ['pymupdf', 'pdfminer', 'ocr']

    for b in backends:
        if b == 'pymupdf':
            try:
                print('尝试使用 PyMuPDF 提取文本...')
                text = extract_with_pymupdf(str(pdf_path))
                if text and text.strip():
                    print('PyMuPDF 提取成功')
                    break
                else:
                    errors.append('PyMuPDF 提取结果为空')
            except Exception as e:
                errors.append(str(e))
        elif b == 'pdfminer':
            try:
                print('尝试使用 pdfminer.six 提取文本...')
                text = extract_with_pdfminer(str(pdf_path))
                if text and text.strip():
                    print('pdfminer 提取成功')
                    break
                else:
                    errors.append('pdfminer 提取结果为空')
            except Exception as e:
                errors.append(str(e))
        elif b == 'ocr':
            try:
                print('尝试使用 OCR 提取（tesseract）... 这一步可能较慢')
                text = extract_with_ocr(str(pdf_path), dpi=args.ocr_dpi, lang=args.ocr_lang)
                if text and text.strip():
                    print('OCR 提取成功')
                    break
                else:
                    errors.append('OCR 提取结果为空')
            except Exception as e:
                errors.append(str(e))
        else:
            errors.append(f'未知后端: {b}')

    if not text:
        print('所有后端均失败，错误信息：')
        for e in errors:
            print('-', e)
        sys.exit(3)

    # 将文本写出为 UTF-8
    try:
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(text)
        print(f'已写入文本到: {output_path}')
    except Exception as e:
        print('写出文本失败：', e)
        sys.exit(4)


if __name__ == '__main__':
    main()
