"""Voice Tutor (智能语音家教) — AI-powered voice tutor for elementary students.

Usage:
    python run.py
    Then open http://127.0.0.1:5003 in your browser.
"""

import logging
import sys
from pathlib import Path


def main():
    project_root = Path(__file__).parent
    sys.path.insert(0, str(project_root))

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )

    from config import ConfigError, load_config
    from tutor.ai_client import AIClient
    from tutor.record_store import RecordStore
    from web.app import create_app

    try:
        config = load_config(project_root)
    except ConfigError as e:
        print(f"配置错误: {e}")
        print("请检查 .env 文件中的配置项。参考 .env.example。")
        sys.exit(1)

    ai_client = AIClient(config)
    record_store = RecordStore(config["RECORDS_DIR"])

    app = create_app(config, ai_client, record_store)

    print()
    print("=" * 50)
    print("  智能语音家教  Voice Tutor")
    print("  面向杭州四年级小学生")
    print(f"  AI 模型: DeepSeek ({config['MODEL']})")
    print("  http://127.0.0.1:5003")
    print("=" * 50)
    print()

    app.run(host="127.0.0.1", port=config["PORT"], debug=False)


if __name__ == "__main__":
    main()
