"""Shared Beijing Model Studio credentials for Qwen text and image requests."""
import getpass
import os
import re

KEY = os.getenv('DASHSCOPE_API_KEY', '').strip()
WORKSPACE = os.getenv('DASHSCOPE_WORKSPACE_ID', '').strip()

def enabled():
    return bool(KEY and (not WORKSPACE or re.fullmatch('[A-Za-z0-9-]{1,64}', WORKSPACE)))

def configure():
    global KEY, WORKSPACE
    if not KEY:
        KEY = getpass.getpass('百炼 API Key（写作和绘图共用，直接回车使用本地模板）：').strip()
    while KEY and not enabled():
        WORKSPACE = input('业务空间 ID 格式错误，请重输或回车使用北京公共域名：').strip()


def endpoint(path):
    if not enabled():
        raise ValueError('请启动 start.bat，配置百炼北京地域的 API Key')
    if not WORKSPACE:
        return 'https://dashscope.aliyuncs.com' + path
    return 'https://' + WORKSPACE + '.cn-beijing.maas.aliyuncs.com' + path

def headers():
    return {'Authorization': 'Bearer ' + KEY, 'Content-Type': 'application/json'}
