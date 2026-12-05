"""业务路由汇总：专用补正工作台路由在前，通用模块资源路由在后。"""
from __future__ import annotations

from app.routers import rectify, resource

# rectify 含固定前缀 /api/rectify，必须排在通配 /api/{module} 之前注册。
ROUTERS = [rectify, resource]
