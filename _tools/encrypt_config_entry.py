# -*- coding: utf-8 -*-
"""为本地 config_ocs.json 生成 enc:v1: 密文（凭据轮换/新环境初始化用）。

用法:
    python -X utf8 _tools\\encrypt_config_entry.py <明文密码>

输出 enc:v1: 密文（与 oracle_conn_kit 内置算法一致，可直接粘进
config_ocs.json 的 password 字段）。明文不落盘、不回显全文。
"""
import getpass
import sys

import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from oracle_conn_kit.oracle_conn import encrypt_value  # noqa: E402


def main() -> int:
    if len(sys.argv) > 1:
        sys.stderr.write("不要把明文密码写在命令行里（会进 shell 历史）。\n"
                         "直接运行本脚本，会提示输入（不回显）。\n")
        return 2
    plain = getpass.getpass("password to encrypt: ")
    if not plain:
        sys.stderr.write("empty input\n")
        return 2
    print(encrypt_value(plain))
    return 0


if __name__ == "__main__":
    sys.exit(main())
