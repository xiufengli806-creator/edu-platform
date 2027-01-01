#!/usr/bin/env python3
"""
B站视频音频转文字脚本
使用 dashscope 文件转写 API（公网 URL）
"""
import os
import json
import time
import httpx
import dashscope
from dashscope.audio.asr import Transcription

API_KEY = "sk-1f26b0ce13f9472e9d1652dcafe3872b"
AUDIO_URL = "http://60.205.216.41/uploads/bilibili_audio.mp3"
OUTPUT_PATH = "/Users/01代码/code/edu/spec-edu5_1/logs/tmp/bilibili_transcript.txt"

dashscope.api_key = API_KEY


def transcribe():
    """使用 dashscope 文件转写 API"""
    print(f"音频 URL: {AUDIO_URL}")
    print()
    
    # 验证 URL
    print("验证 URL 可访问...")
    resp = httpx.head(AUDIO_URL, timeout=10)
    print(f"  状态: {resp.status_code}, 大小: {resp.headers.get('content-length', 'unknown')} bytes")
    
    # 提交任务
    print("提交转写任务 (sensevoice-v1)...")
    task_response = Transcription.async_call(
        model='sensevoice-v1',
        file_urls=[AUDIO_URL],
        language_hints=['zh', 'en'],
    )
    
    print(f"提交结果: code={task_response.status_code}")
    
    if task_response.status_code != 200:
        print(f"错误: {task_response}")
        return None
    
    task_id = task_response.output.task_id
    print(f"任务ID: {task_id}")
    
    # 轮询等待
    print("等待转写完成...")
    for i in range(180):
        result = Transcription.fetch(task=task_response)
        status = result.output.task_status
        
        if status == 'SUCCEEDED':
            print("转写完成!")
            # 打印完整结果
            print(f"\n完整结果对象: {result}")
            print(f"Output: {result.output}")
            
            # 保存完整结果
            raw_path = OUTPUT_PATH + ".raw.json"
            with open(raw_path, 'w', encoding='utf-8') as f:
                json.dump(str(result.output), f, ensure_ascii=False, indent=2)
            
            return extract_text(result)
        elif status == 'FAILED':
            print(f"转写失败: {result.output}")
            return None
        
        print(f"  状态: {status} ({i*5}s)...")
        time.sleep(5)
    
    print("超时!")
    return None


def extract_text(result):
    """从转写结果提取文本"""
    text_parts = []
    
    output = result.output
    
    # output 可能是 dict 或对象
    if isinstance(output, dict):
        results = output.get('results', [])
    else:
        results = getattr(output, 'results', [])
    
    print(f"Results 数量: {len(results)}")
    
    for r in results:
        # r 可能是 dict 或对象
        if isinstance(r, dict):
            url = r.get('transcription_url')
        else:
            url = getattr(r, 'transcription_url', None)
        
        if url:
            print(f"下载转写结果...")
            resp = httpx.get(url, timeout=60)
            if resp.status_code == 200:
                data = resp.json()
                print(f"数据结构: {list(data.keys())}")
                
                # 保存原始 JSON
                raw_json_path = OUTPUT_PATH + ".detail.json"
                with open(raw_json_path, 'w', encoding='utf-8') as f:
                    json.dump(data, f, ensure_ascii=False, indent=2)
                print(f"详细结果已保存: {raw_json_path}")
                
                # 解析文本
                # sensevoice 格式: transcripts -> sentences
                transcripts = data.get('transcripts', [])
                print(f"Transcripts 数量: {len(transcripts)}")
                
                for t in transcripts:
                    sentences = t.get('sentences', [])
                    print(f"  Sentences: {len(sentences)}")
                    for s in sentences:
                        text = s.get('text', '')
                        if text:
                            text_parts.append(text)
    
    return '\n'.join(text_parts)


def save_result(text):
    """保存转写结果"""
    print(f"\n转写成功! 文本长度: {len(text)} 字符")
    with open(OUTPUT_PATH, 'w', encoding='utf-8') as f:
        f.write(text)
    print(f"已保存到: {OUTPUT_PATH}")
    print(f"\n前 3000 字符:\n{text[:3000]}")


def main():
    text = transcribe()
    if text and len(text) > 100:
        save_result(text)
    else:
        print(f"\n转写失败或文本太短: {len(text) if text else 0} 字符")


if __name__ == "__main__":
    main()
