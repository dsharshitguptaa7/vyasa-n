from fastapi import APIRouter
from app.api.routes import health, pillars, users, roles, permissions, notifications, auth, applicant, visitor, executive_reports, vc_directives, contact_us
from app.modules import modules_router
from app.admin import router as admin_router
from app.watchdog import router as watchdog_router

from app.modules.phd_rag import phd_rag_router

api_router = APIRouter()

# Public Ph.D. Admission RAG Assistant (No login required)
api_router.include_router(phd_rag_router)

# Public Main Website Visitor Counter (No login required)
api_router.include_router(visitor.router)

# Public Contact Us (No login required)
api_router.include_router(contact_us.router)

# Core API routes
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(applicant.router)
api_router.include_router(pillars.router)
api_router.include_router(users.router)
api_router.include_router(roles.router)
api_router.include_router(permissions.router)
api_router.include_router(notifications.router)
api_router.include_router(executive_reports.router)
api_router.include_router(vc_directives.router)

# Veda Governance Modules
api_router.include_router(modules_router)

# Administration Console
api_router.include_router(admin_router)

# AI Knowledge Centre Administration (/api/v1/admin/knowledge-centre)
from app.modules.knowledge_centre.router import router as knowledge_centre_admin_router
api_router.include_router(knowledge_centre_admin_router, prefix="/v1/admin/knowledge-centre")

# Scholar-Facing AI Knowledge Centre Assistant Gateway (/api/v1/assistant)
from app.modules.knowledge_centre.assistant_router import router as knowledge_centre_assistant_router
api_router.include_router(knowledge_centre_assistant_router)

# Operational Watchdog
api_router.include_router(watchdog_router)

