"""Entry point for HK IPO Analyzer.

Usage:
    python run.py
    Then open http://127.0.0.1:5000 in your browser.
"""

import sys
import webbrowser
from pathlib import Path


def main():
    # Add project root to path
    project_root = Path(__file__).parent
    sys.path.insert(0, str(project_root))

    from web.app import create_app

    app = create_app(
        cache_dir=project_root / "data" / "cache",
        manual_dir=project_root / "data" / "manual",
    )

    # Open browser after a short delay
    import threading
    def open_browser():
        import time
        time.sleep(0.8)
        webbrowser.open("http://127.0.0.1:5000")
    threading.Thread(target=open_browser, daemon=True).start()

    print("=" * 50)
    print("  港股打新分析工具  HK IPO Analyzer")
    print("  http://127.0.0.1:5000")
    print("=" * 50)
    print()
    print("正在启动服务器...")
    print("浏览器即将自动打开，如未打开请手动访问上述地址。")
    print("按 Ctrl+C 停止服务器。")

    app.run(host="127.0.0.1", port=5000, debug=False)


if __name__ == "__main__":
    main()
