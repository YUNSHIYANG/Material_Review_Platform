"""手动建表和升级旧库，自动建表关闭时在启动前执行。"""
from .database import engine, prepare_schema

if __name__ == "__main__":
    prepare_schema(engine)
