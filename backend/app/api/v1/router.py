from fastapi import APIRouter

from app.api.v1 import (
    admin,
    auth,
    bots,
    campaigns,
    chat,
    contacts,
    dashboard,
    home,
    media,
    pages,
    settings as settings_api,
    subscriptions,
    templates,
    users,
    vendors,
    webhooks,
    whatsapp,
)

api_v1 = APIRouter(prefix="/api/v1")
api_v1.include_router(auth.router)
api_v1.include_router(users.router)
api_v1.include_router(vendors.router)
api_v1.include_router(dashboard.router)
api_v1.include_router(settings_api.router)
api_v1.include_router(contacts.router)
api_v1.include_router(chat.router)
api_v1.include_router(templates.router)
api_v1.include_router(campaigns.router)
api_v1.include_router(media.router)
api_v1.include_router(whatsapp.router)
api_v1.include_router(bots.router)
api_v1.include_router(pages.router)
api_v1.include_router(home.router)
api_v1.include_router(subscriptions.router)
api_v1.include_router(admin.router)
api_v1.include_router(webhooks.router)
