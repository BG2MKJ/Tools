"""
下载一系列图片并合成为一个 PDF。

默认示例（PowerShell）:
python down...py --url-template "url...{x}.pdf" output.py

参数:
  --start START       起始序号（默认 1）
  --end END           结束序号（默认 66，包含）
  --url-template URL  带有 {x} 占位符的 URL 模板（默认使用题主给定的 URL）
  --output FILE       输出 PDF 文件名（默认 images.pdf）
  --workers N         并发下载线程数（默认 8）
  --skip-missing      遇到 404 或无法下载时跳过（默认 True）
  --retries N         单张图片的重试次数（默认 3）

实现细节：
- 使用 requests 下载图片，带重试与指数退避
- 使用 ThreadPoolExecutor 并发下载
- 使用 Pillow 合成 PDF（按数字序排序）

"""
from __future__ import annotations
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import requests
import time
import sys
import tempfile
from PIL import Image
import os


def download_one(url: str, dest: Path, retries: int = 3, timeout: float = 10.0) -> bool:
    """下载单张图片到 dest 路径，返回是否成功。"""
    attempt = 0
    while attempt <= retries:
        try:
            resp = requests.get(url, stream=True, timeout=timeout)
            if resp.status_code == 200:
                with open(dest, 'wb') as f:
                    for chunk in resp.iter_content(1024 * 8):
                        if chunk:
                            f.write(chunk)
                return True
            elif resp.status_code == 404:
                # 404 不用重试
                return False
            else:
                attempt += 1
                time.sleep(0.5 * attempt)
        except requests.RequestException:
            attempt += 1
            time.sleep(0.5 * attempt)
    return False


def download_range(url_template: str, start: int, end: int, workers: int = 8, retries: int = 3, skip_missing: bool = True):
    tmpdir = Path(tempfile.mkdtemp(prefix='imgs_'))
    print(f'临时目录: {tmpdir}')
    tasks = {}
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futures = {}
        for i in range(start, end + 1):
            url = url_template.format(x=i)
            # 零填充文件名，保证按字符串排序正确
            name = f"{i:03d}.png"
            dest = tmpdir / name
            futures[ex.submit(download_one, url, dest, retries)] = (i, url, dest)

        results = {}
        for fut in as_completed(futures):
            i, url, dest = futures[fut]
            try:
                ok = fut.result()
            except Exception as e:
                print(f'[!] {i} 下载异常: {e}')
                ok = False
            if ok:
                results[i] = dest
                print(f'[+] {i} 下载成功 -> {dest.name}')
            else:
                if skip_missing:
                    print(f'[-] {i} 无法下载 (跳过): {url}')
                else:
                    print(f'[!] {i} 无法下载，任务终止')
                    raise RuntimeError(f'下载失败: {i} -> {url}')

    return tmpdir, results


def images_to_pdf(image_paths: list[Path], output_pdf: Path):
    if not image_paths:
        raise ValueError('没有图片可合并')
    imgs = []
    for p in image_paths:
        try:
            im = Image.open(p)
            # 转为 RGB，Pillow 的 save(..., save_all=True) 要求一致模式
            if im.mode != 'RGB':
                im = im.convert('RGB')
            imgs.append(im)
        except Exception as e:
            print(f'无法打开图片 {p}: {e}')
    if not imgs:
        raise ValueError('打开图片失败')

    first, rest = imgs[0], imgs[1:]
    first.save(output_pdf, format='PDF', save_all=True, append_images=rest)
    print(f'已合成 PDF: {output_pdf} ({len(imgs)} 页)')


def main():
    parser = argparse.ArgumentParser(description='下载一系列图片并合成为 PDF')
    parser.add_argument('--start', type=int, default=1)
    parser.add_argument('--end', type=int, default=66)
    parser.add_argument('--url-template', type=str, default='https://s3.cldisk.com/sv-w9/doc/03/f4/fb/28477bd55a95ddf1084674232d24babb/thumb/{x}.png', help='URL 模板，使用 {x} 占位')
    parser.add_argument('--output', type=str, default='images.pdf', help='输出 PDF 文件名')
    parser.add_argument('--workers', type=int, default=8, help='并发下载线程数')
    parser.add_argument('--retries', type=int, default=3, help='每张图片的重试次数')
    parser.add_argument('--skip-missing', action='store_true', help='遇到 404 时跳过（默认 False），建议带上')
    # 如果命令行显式包含 -h/--help，则打印帮助并退出（避免后续逻辑在某些环境下继续执行）
    # argparse.parse_args() 本身也会处理帮助，但在某些自动化或集成场景下，
    # 我们希望显式检测并显示帮助后立即退出。
    if any(a in sys.argv for a in ('-h', '--help')):
        parser.print_help()
        sys.exit(0)

    args = parser.parse_args()

    out_pdf = Path(args.output).resolve()

    print(f'开始下载 {args.start}..{args.end} -> 合并为 {out_pdf}')
    tmpdir, results = download_range(args.url_template, args.start, args.end, workers=args.workers, retries=args.retries, skip_missing=args.skip_missing)

    # 按序号排序
    ordered = [results[i] for i in sorted(results.keys())]

    if not ordered:
        print('没有成功下载任何图片，退出')
        sys.exit(2)

    try:
        images_to_pdf(ordered, out_pdf)
    except Exception as e:
        print('合成 PDF 出错：', e)
        sys.exit(3)

    print('完成。临时文件保留于:', tmpdir)
    print('如果一切正常，可删除临时目录以释放空间。')


if __name__ == '__main__':
    main()
