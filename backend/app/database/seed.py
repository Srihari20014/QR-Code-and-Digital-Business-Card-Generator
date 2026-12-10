"""Seed default card templates and optional env-configured initial super admin."""

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import hash_password
from app.models.models import CardTemplate, Subscription, User, UserProfile

DEFAULT_TEMPLATES = [
    {
        "name": "Nordic Minimal",
        "category": "minimal",
        "description": "Clean white canvas with electric blue accents and generous whitespace.",
        "theme_mode": "light",
        "background_color": "#FFFFFF",
        "accent_color": "#2563EB",
        "text_color": "#111827",
        "button_color": "#2563EB",
        "font_family": "Inter",
        "layout_style": "centered",
        "is_premium": False,
    },
    {
        "name": "Executive Navy",
        "category": "corporate",
        "description": "Authoritative deep navy corporate card tailored for leaders and consultants.",
        "theme_mode": "dark",
        "background_color": "#111827",
        "accent_color": "#3B82F6",
        "text_color": "#F9FAFB",
        "button_color": "#2563EB",
        "font_family": "Inter",
        "layout_style": "left-aligned",
        "is_premium": False,
    },
    {
        "name": "Violet Studio",
        "category": "creative",
        "description": "Vibrant electric violet & indigo studio aesthetic for designers and creators.",
        "theme_mode": "light",
        "background_color": "#FAF5FF",
        "accent_color": "#7C3AED",
        "text_color": "#1E1B4B",
        "button_color": "#7C3AED",
        "font_family": "Plus Jakarta Sans",
        "layout_style": "split-banner",
        "is_premium": False,
    },
    {
        "name": "Campus Portfolio",
        "category": "student",
        "description": "Crisp sky-slate portfolio layout built for students, researchers, and grads.",
        "theme_mode": "light",
        "background_color": "#F8FAFC",
        "accent_color": "#0EA5E9",
        "text_color": "#0F172A",
        "button_color": "#2563EB",
        "font_family": "Inter",
        "layout_style": "compact-grid",
        "is_premium": False,
    },
    {
        "name": "Obsidian Glass",
        "category": "creative",
        "description": "Sleek dark obsidian surface with violet highlights for tech founders.",
        "theme_mode": "dark",
        "background_color": "#090D16",
        "accent_color": "#8B5CF6",
        "text_color": "#F3F4F6",
        "button_color": "#7C3AED",
        "font_family": "Space Grotesk",
        "layout_style": "split-banner",
        "is_premium": True,
    },
]


def seed_defaults(db: Session) -> None:
    """Idempotently populate card templates and optional env-configured super admin."""
    for tpl in DEFAULT_TEMPLATES:
        exists = db.query(CardTemplate).filter(CardTemplate.name == tpl["name"]).first()
        if not exists:
            db.add(CardTemplate(**tpl))

    settings = get_settings()
    if settings.SEED_SUPERADMIN_EMAIL and settings.SEED_SUPERADMIN_PASSWORD:
        admin = db.query(User).filter(User.email == settings.SEED_SUPERADMIN_EMAIL.lower()).first()
        if not admin:
            admin = User(
                full_name="Platform Super Admin",
                email=settings.SEED_SUPERADMIN_EMAIL.lower(),
                password_hash=hash_password(settings.SEED_SUPERADMIN_PASSWORD),
                role="super_admin",
                status="active",
                is_email_verified=True,
            )
            db.add(admin)
            db.flush()
            db.add(UserProfile(user_id=admin.id, job_title="Super Administrator"))
            db.add(Subscription(user_id=admin.id, plan_name="premium", max_cards=999, max_dynamic_qrs=999))
        else:
            if admin.role != "super_admin":
                admin.role = "super_admin"
            if not admin.is_email_verified:
                admin.is_email_verified = True
            if admin.status != "active":
                admin.status = "active"

    db.commit()
