import sys
sys.stdout.reconfigure(encoding='utf-8')
data = open('task_progress.md', 'rb').read()
try:
    text = data.decode('utf-8')
except UnicodeDecodeError:
    text = data.decode('gbk', errors='replace')
print(text[-3500:])
