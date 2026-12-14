"""Start the local demo in one console. Ctrl+C stops the app, not Docker or Ollama."""
from pathlib import Path
import socket
import subprocess
import sys
import time
import urllib.request

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "backend"))
from app.core.config import get_settings
from app.core.db import connect
from pymysql import OperationalError


def run(*args):
    subprocess.run(args, cwd=root, check=True)


def start():
    settings = get_settings()
    for port in (8000, 5173):
        with socket.socket() as sock:
            if sock.connect_ex(("127.0.0.1", port)) == 0:
                sys.exit(f"端口 {port} 已占用。如果课知已启动，请直接访问 http://127.0.0.1:5173")
    if subprocess.run(["docker", "info"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode:
        run("docker", "desktop", "start")
    run("docker", "compose", "up", "-d", "seekdb")
    for attempt in range(60):
        try:
            connect(root=True, database="").close()
            break
        except OperationalError as exc:
            if exc.args[0] not in {2003, 2013} or attempt == 59:
                raise
            time.sleep(2)
    py = sys.executable
    subprocess.run([py, "-m", "app.bootstrap"], cwd=root/"backend", check=True)
    worker = [py, "-m", "app.workers.documents"]
    if settings.model_mode == "local":
        models = subprocess.check_output(["ollama", "list"], text=True, encoding="utf8")
        for name in ("qwen3:4b", "qwen3-embedding:0.6b"):
            if name not in models.split():
                sys.exit("未安装模型，请先执行 ollama pull " + name)
        worker.append("--local-index")
    else:
        print("云端模式，提问将调用付费接口。资料向量化请按 README 手动执行。")
    services = []
    try:
        for command, folder in [
            ([py,"-m","uvicorn","app.main:app","--host","127.0.0.1","--port","8000"],"backend"),
            (worker,"backend"),
            (["node","node_modules/vite/bin/vite.js","--host","127.0.0.1"],"frontend")
        ]:
            services.append(subprocess.Popen(command, cwd=root/folder))
        for tick in range(60):
            if any(p.poll() is not None for p in services):
                sys.exit("服务启动失败，请检查上方错误。")
            try:
                with urllib.request.urlopen("http://127.0.0.1:8000/api/v1/health",timeout=2) as r:
                    if r.status == 200:
                        with urllib.request.urlopen("http://127.0.0.1:5173/", timeout=2) as page:
                            if page.status == 200:
                                break
            except OSError:
                time.sleep(1)
        else:
            sys.exit("服务未就绪，请检查数据库和端口。")
        print("\n课知已就绪 → http://127.0.0.1:5173  本窗口按 Ctrl+C 停止应用。", flush=True)
        while all(p.poll() is None for p in services):
            time.sleep(1)
        sys.exit("有服务退出，请检查上方错误。")
    except KeyboardInterrupt:
        print("正在关闭课知")
    finally:
        for p in services:
            if p.poll() is None:
                p.terminate()
            p.wait()


if __name__ == "__main__":
    start()
