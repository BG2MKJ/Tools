import json
import requests
import time
from openai import OpenAI
import threading
import sys

version = (1,0,0)
api_key="sk-7f68694439df41e08ce2e709851f8d64"
client = OpenAI(api_key=api_key, base_url="https://api.deepseek.com/v1")
is_translating = False
translation_thread = None

def query_balance(api_key=api_key):
    url = "https://api.deepseek.com/user/balance"

    payload={}
    headers = {
    'Accept': 'application/json',
    'Authorization': 'Bearer sk-7f68694439df41e08ce2e709851f8d64'
    }

    response = requests.request("GET", url, headers=headers, data=payload)
    
    return str(json.loads(response.text)["balance_infos"][0]["total_balance"])

def is_chinese(text):
    """检查文本是否包含中文字符"""
    for char in text:
        if '\u4e00' <= char <= '\u9fff':
            return True
    return False

def translate_in_thread(text):
    """在线程中执行翻译任务"""
    global is_translating
    try:
        if is_chinese(text):
            prompt = "中译英,要求翻译专业化,表述要长且啰嗦."
        else:
            prompt = "将以下英文翻译为中文,如果原文有语法错误,请直接指出并修正."

        response = client.chat.completions.create(
            model="deepseek-chat",
            messages=[
                {"role": "system", "content": prompt},
                {"role": "user", "content": text},
            ],
            stream=False
        )
        translation = response.choices[0].message.content
        print(f"{translation}\n")

    except Exception as e:
        print(f"\n发生错误: {e}")
    finally:
        is_translating = False
        # 刷新余额并显示提示符
        try:
            money = query_balance()
            sys.stdout.write(f"[translate@({money})]$")
            sys.stdout.flush()
        except Exception as e:
            sys.stdout.write(f"[translate@(error)]${e}")
            sys.stdout.flush()


def main():
    global is_translating, translation_thread
    print("V",version)
    print("AI翻译,输入翻译文本:")
    try:
        money = query_balance()
        sys.stdout.write(f"[translate@({money})]$")
        sys.stdout.flush()
    except Exception as e:
        sys.stdout.write(f"[translate@(error)]${e}")
        sys.stdout.flush()

    while True:
        try:
            # 使用非阻塞方式读取输入
            if is_translating:
                # 如果仍在翻译，短暂休眠后继续循环，避免CPU占用过高
                time.sleep(0.1)
                # 检查线程是否结束
                if translation_thread and not translation_thread.is_alive():
                    translation_thread.join()
                    translation_thread = None
                continue

            # 等待用户输入
            user_input = input()

            if user_input.strip():
                if is_translating:
                    print("请等待请求响应")
                    continue
                
                is_translating = True
                translation_thread = threading.Thread(target=translate_in_thread, args=(user_input,))
                translation_thread.start()

        except (KeyboardInterrupt, EOFError):
            print("\n程序退出。")
            if translation_thread and translation_thread.is_alive():
                print("等待翻译线程结束...")
                translation_thread.join()
            break
        except Exception as e:
            print(f"\n发生未知错误: {e}")
            is_translating = False # 重置状态
            # 尝试再次显示提示符
            try:
                money = query_balance()
                sys.stdout.write(f"\n[translate@({money})]$")
                sys.stdout.flush()
            except:
                 sys.stdout.write(f"\n[translate@(error)]$")
                 sys.stdout.flush()


if __name__ == "__main__":
    main()



