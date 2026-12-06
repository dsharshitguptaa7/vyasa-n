import logging
from typing import List, Dict, Tuple, Any, Optional
from sqlalchemy.orm import Session
from sqlalchemy import select, func
from app.core.database import SessionLocal
from app.models.role import Role
from app.models.permission import Permission

logger = logging.getLogger("vyasa.seed_service")

INITIAL_PERMISSIONS: List[Dict[str, str]] = [
    # User & Identity domain
    {"name": "users:read", "resource": "users", "action": "read", "description": "View user profiles and accounts"},
    {"name": "users:manage", "resource": "users", "action": "manage", "description": "Create, edit, or deactivate user accounts"},
    
    # Roles & RBAC domain
    {"name": "roles:read", "resource": "roles", "action": "read", "description": "View system roles and permission matrices"},
    {"name": "roles:manage", "resource": "roles", "action": "manage", "description": "Assign or modify role definitions"},
    
    # Pillar Registry domain
    {"name": "pillars:read", "resource": "pillars", "action": "read", "description": "Discover registered ecosystem pillars"},
    {"name": "pillars:manage", "resource": "pillars", "action": "manage", "description": "Register, configure, or toggle pillar status"},
    
    # Governance & Institutional Review domain
    {"name": "governance:access", "resource": "governance", "action": "access", "description": "Access institutional governance console"},
    {"name": "governance:review", "resource": "governance", "action": "review", "description": "Review and adjudicate submissions"},
    
    # Applicant domain
    {"name": "applications:submit", "resource": "applications", "action": "submit", "description": "Submit applications and requests"},
    {"name": "applications:read", "resource": "applications", "action": "read", "description": "View submitted application statuses"},
    
    # Notifications domain
    {"name": "notifications:read", "resource": "notifications", "action": "read", "description": "View platform notifications"},
    {"name": "notifications:manage", "resource": "notifications", "action": "manage", "description": "Dispatch or manage notifications"},

    # Sama Veda (Research Recognition & Communication CMS) domain
    {"name": "sama:read", "resource": "sama_veda", "action": "read", "description": "Read all Sama Veda research records, drafts, and archives"},
    {"name": "sama:content:edit", "resource": "sama_veda", "action": "edit", "description": "Create and edit publications, bulletins, CAM-AI projects, and spotlights"},
    {"name": "sama:content:publish", "resource": "sama_veda", "action": "publish", "description": "Publish, unpublish, and archive research bulletins and publications"},
    {"name": "sama:author:verify", "resource": "sama_veda", "action": "verify", "description": "Verify and reconcile researcher and author Scopus identities"},
    {"name": "sama:certificate:manage", "resource": "sama_veda", "action": "manage", "description": "Upload, generate, and issue research felicitation certificates"},
    {"name": "sama:certificate:revoke", "resource": "sama_veda", "action": "revoke", "description": "Revoke issued felicitation certificates with audited justification"},
    {"name": "sama:content:import", "resource": "sama_veda", "action": "import", "description": "Import and reconcile historical research records via batch CMS"},
    {"name": "anudaan:read", "resource": "anudaan", "action": "read", "description": "View institutional incentive claims, impact metrics, and disbursement records"},
    {"name": "anudaan:finance:manage", "resource": "anudaan", "action": "finance:manage", "description": "Record, verify, and reverse financial incentive disbursements"},
    {"name": "anudaan:gallery:edit", "resource": "anudaan", "action": "gallery:edit", "description": "Manage researcher recognition gallery items, photos, and consent flags"},
    {"name": "anudaan:config:manage", "resource": "anudaan", "action": "config:manage", "description": "Configure public showcase visibility, reporting years, and advisories"},

    # Vice Chancellor Executive Command Centre & Governance domain
    {"name": "vc:accounts:manage", "resource": "vc_accounts", "action": "manage", "description": "Create, disable, reactivate, and reset Vice Chancellor accounts (Super Admin only)"},
    {"name": "vc:command:access", "resource": "vc_command", "action": "access", "description": "Access the Vice Chancellor Executive Command Centre"},
    {"name": "vc:overview:read", "resource": "vc_command", "action": "overview:read", "description": "View cross-pillar executive overview intelligence"},
    {"name": "vc:directory:read", "resource": "vc_command", "action": "directory:read", "description": "View institutional authority directory and performance summaries"},
    {"name": "vc:analytics:read", "resource": "vc_command", "action": "analytics:read", "description": "View cross-pillar executive performance analytics"},
    {"name": "vc:audit:read", "resource": "vc_command", "action": "audit:read", "description": "Inspect ecosystem-wide audit and activity trails"},
    {"name": "vc:documents:read", "resource": "vc_command", "action": "documents:read", "description": "Browse and download authorized institutional documents"},
    {"name": "vc:search:global", "resource": "vc_command", "action": "search:global", "description": "Execute cross-pillar executive global search"},
    {"name": "vc:reports:read", "resource": "vc_reports", "action": "read", "description": "View executive report history and frozen snapshots"},
    {"name": "vc:reports:generate", "resource": "vc_reports", "action": "generate", "description": "Generate ecosystem, pillar, and comparative executive PDF reports"},
    {"name": "vc:directives:create", "resource": "vc_directives", "action": "create", "description": "Initiate direct executive directive conversations with authorities"},
    {"name": "vc:directives:manage", "resource": "vc_directives", "action": "manage", "description": "Send messages and track directive status in active VC conversations"},
    {"name": "vc:directives:terminate", "resource": "vc_directives", "action": "terminate", "description": "Terminate VC directive conversations making them permanently read-only"},
    {"name": "sama:vc:approve", "resource": "sama_veda", "action": "vc:approve", "description": "Execute Vice Chancellor final approval on Sama Veda felicitation certificates"},
]

INITIAL_ROLES: List[Dict[str, str]] = [
    {
        "name": "super_admin",
        "description": "Supreme central platform administrator with full governance and configuration rights",
        "is_system": True,
    },
    {
        "name": "administrator",
        "description": "Ecosystem administrator with full platform governance and configuration rights",
        "is_system": True,
    },
    {
        "name": "authority",
        "description": "Institutional authority with governance adjudication and review privileges",
        "is_system": True,
    },
    {
        "name": "sama_content_admin",
        "description": "Delegated Sama Veda administrator with publication, bulletin, author verification, and certificate issuance rights",
        "is_system": True,
    },
    {
        "name": "sama_content_editor",
        "description": "Delegated Sama Veda content editor with draft creation and editing rights",
        "is_system": True,
    },
    {
        "name": "anudaan_admin",
        "description": "Delegated ANUDAAN administrator with full incentive, finance, gallery, and configuration rights",
        "is_system": True,
    },
    {
        "name": "anudaan_finance_officer",
        "description": "Finance officer authorized to record and verify incentive bank disbursements",
        "is_system": True,
    },
    {
        "name": "anudaan_gallery_editor",
        "description": "Content editor authorized to manage researcher recognition gallery items",
        "is_system": True,
    },
    {
        "name": "vice_chancellor",
        "description": "Supreme executive institutional authority with ecosystem-wide visibility, reporting, and executive directives",
        "is_system": True,
    },
    {
        "name": "applicant",
        "description": "Student, scholar, or applicant accessing ecosystem services and tracking submissions",
        "is_system": True,
    },
    {
        "name": "supervisor",
        "description": "SHODHSETU Ph.D. Supervisor / Faculty Researcher accessing self-service research profile",
        "is_system": True,
    },
]

VC_ONLY_PERMISSIONS = (
    "vc:command:access",
    "vc:overview:read",
    "vc:directory:read",
    "vc:analytics:read",
    "vc:audit:read",
    "vc:documents:read",
    "vc:search:global",
    "vc:reports:read",
    "vc:reports:generate",
    "vc:directives:create",
    "vc:directives:manage",
    "vc:directives:terminate",
    "sama:vc:approve",
)

ROLE_PERMISSION_MAP: Dict[str, List[str]] = {
    "super_admin": [
        p["name"] for p in INITIAL_PERMISSIONS
        if p["name"] not in VC_ONLY_PERMISSIONS
    ],
    "administrator": [
        p["name"] for p in INITIAL_PERMISSIONS
        if p["name"] != "sama:certificate:revoke"
        and p["name"] != "vc:accounts:manage"
        and p["name"] not in VC_ONLY_PERMISSIONS
    ],
    "vice_chancellor": list(VC_ONLY_PERMISSIONS),
    "sama_content_admin": [
        "sama:read",
        "sama:content:edit",
        "sama:content:publish",
        "sama:author:verify",
        "sama:certificate:manage",
        "sama:content:import",
        "pillars:read",
        "notifications:read",
    ],
    "sama_content_editor": [
        "sama:read",
        "sama:content:edit",
        "pillars:read",
        "notifications:read",
    ],
    "anudaan_admin": [
        "anudaan:read",
        "anudaan:finance:manage",
        "anudaan:gallery:edit",
        "anudaan:config:manage",
        "pillars:read",
        "notifications:read",
    ],
    "anudaan_finance_officer": [
        "anudaan:read",
        "anudaan:finance:manage",
        "pillars:read",
        "notifications:read",
    ],
    "anudaan_gallery_editor": [
        "anudaan:read",
        "anudaan:gallery:edit",
        "pillars:read",
        "notifications:read",
    ],
    "authority": [
        "pillars:read",
        "governance:access",
        "governance:review",
        "applications:read",
        "notifications:read",
    ],
    "applicant": [
        "pillars:read",
        "applications:submit",
        "applications:read",
        "notifications:read",
    ],
}


INITIAL_PILLARS: List[Dict[str, Any]] = [
    {
        "pillar_key": "pillar-1",
        "name": "Pillar 1",
        "description": "Foundational academic subsystem designed to interface with core governance services through standardized institutional contracts.",
        "status": "scheduled",
        "version": "0.1.0",
        "is_enabled": True,
        "metadata_json": {
            "subtitle": "Modular Ecosystem Subsystem",
            "icon": "academic",
            "route": "/pillars/pillar-1",
            "badgeLabel": "Scheduled",
            "badgeVariant": "gold",
            "requiredRoles": [],
        },
    },
    {
        "pillar_key": "pillar-2",
        "name": "Pillar 2",
        "description": "Dedicated research and scholarship subsystem establishing independent workflows with ecosystem-wide single sign-on and verification.",
        "status": "scheduled",
        "version": "0.1.0",
        "is_enabled": True,
        "metadata_json": {
            "subtitle": "Modular Ecosystem Subsystem",
            "icon": "research",
            "route": "/pillars/pillar-2",
            "badgeLabel": "Scheduled",
            "badgeVariant": "gold",
            "requiredRoles": [],
        },
    },
    {
        "pillar_key": "pillar-3",
        "name": "Pillar 3",
        "description": "Institutional operations and evaluation subsystem integrating with central policy repositories and administrative registries.",
        "status": "scheduled",
        "version": "0.1.0",
        "is_enabled": True,
        "metadata_json": {
            "subtitle": "Modular Ecosystem Subsystem",
            "icon": "operations",
            "route": "/pillars/pillar-3",
            "badgeLabel": "Scheduled",
            "badgeVariant": "gold",
            "requiredRoles": [],
        },
    },
    {
        "pillar_key": "nivaran",
        "name": "NIVARAN",
        "description": "Intelligent university grievance redressal and resolution platform, featuring AI-assisted ticket triage, transparent escalations, and automated tracking.",
        "status": "development",
        "version": "0.1.0",
        "is_enabled": True,
        "metadata_json": {
            "subtitle": "AI-Assisted Grievance Redressal",
            "icon": "shield",
            "route": "/pillars/nivaran",
            "badgeLabel": "In Development",
            "badgeVariant": "saffron",
            "requiredRoles": [],
        },
    },
]


def seed_roles_and_permissions(db: Session) -> Tuple[int, int]:
    """
    Idempotent seeding mechanism for core VYASA roles and permissions.
    Safe to execute repeatedly without duplicating entries.
    Returns (roles_seeded_count, permissions_seeded_count).
    """
    # 1. Seed Permissions
    permissions_map: Dict[str, Permission] = {}
    for perm_data in INITIAL_PERMISSIONS:
        stmt = select(Permission).where(Permission.name == perm_data["name"])
        existing = db.execute(stmt).scalar_one_or_none()
        if not existing:
            perm = Permission(
                name=perm_data["name"],
                resource=perm_data["resource"],
                action=perm_data["action"],
                description=perm_data["description"],
            )
            db.add(perm)
            db.flush()
            permissions_map[perm.name] = perm
        else:
            permissions_map[existing.name] = existing

    # 2. Seed Roles
    roles_map: Dict[str, Role] = {}
    for role_data in INITIAL_ROLES:
        stmt = select(Role).where(Role.name == role_data["name"])
        existing = db.execute(stmt).scalar_one_or_none()
        if not existing:
            role = Role(
                name=role_data["name"],
                description=role_data["description"],
                is_system=role_data["is_system"],
            )
            db.add(role)
            db.flush()
            roles_map[role.name] = role
        else:
            roles_map[existing.name] = existing

    # 3. Associate Permissions to Roles idempotently
    for role_name, perm_names in ROLE_PERMISSION_MAP.items():
        role = roles_map.get(role_name)
        if not role:
            continue
        
        current_perm_names = {p.name for p in role.permissions}
        for p_name in perm_names:
            if p_name not in current_perm_names and p_name in permissions_map:
                role.permissions.append(permissions_map[p_name])

    db.commit()
    return len(roles_map), len(permissions_map)


def seed_default_pillars(db: Session) -> int:
    """
    Idempotent seeding mechanism for initial VYASA ecosystem pillars in pillar_registry.
    """
    from app.models.pillar import PillarRegistry
    seeded_count = 0
    for pillar_data in INITIAL_PILLARS:
        stmt = select(PillarRegistry).where(PillarRegistry.pillar_key == pillar_data["pillar_key"])
        existing = db.execute(stmt).scalar_one_or_none()
        if not existing:
            pillar = PillarRegistry(
                pillar_key=pillar_data["pillar_key"],
                name=pillar_data["name"],
                description=pillar_data["description"],
                status=pillar_data["status"],
                version=pillar_data["version"],
                is_enabled=pillar_data["is_enabled"],
                metadata_json=pillar_data["metadata_json"],
            )
            db.add(pillar)
            seeded_count += 1
    db.commit()
    return seeded_count


def is_governance_bootstrapped(db: Session, entity: Optional[str] = None) -> bool:
    """
    Checks if initial governance configuration (Subject Clusters, Subjects, Categories)
    has already been bootstrapped.
    Once bootstrapped, CMS-managed configuration is the persistent source of truth,
    and startup seeding will never overwrite, realign, or resurrect administrator-modified records.
    """
    try:
        from app.models.settings import SystemSetting
        setting = db.scalar(
            select(SystemSetting).where(SystemSetting.key == "governance.taxonomy_bootstrapped")
        )
        if setting and setting.value and setting.value.strip().lower() == "true":
            return True
    except Exception:
        pass

    # Entity-specific check if system_settings flag is not yet persisted
    try:
        from app.modules.atharva_veda.nivaran.models.taxonomy import SubjectCluster, Category
        if entity == "clusters":
            cluster_count = db.scalar(select(func.count(SubjectCluster.id))) or 0
            return cluster_count > 0
        elif entity == "categories":
            cat_count = db.scalar(select(func.count(Category.id))) or 0
            return cat_count > 0
        else:
            cluster_count = db.scalar(select(func.count(SubjectCluster.id))) or 0
            cat_count = db.scalar(select(func.count(Category.id))) or 0
            return cluster_count > 0 and cat_count > 0
    except Exception:
        pass

    return False


def mark_governance_bootstrapped(db: Session) -> None:
    """
    Records in system_settings that initial governance taxonomy has been bootstrapped.
    """
    try:
        from app.models.settings import SystemSetting
        setting = db.scalar(
            select(SystemSetting).where(SystemSetting.key == "governance.taxonomy_bootstrapped")
        )
        if not setting:
            setting = SystemSetting(
                key="governance.taxonomy_bootstrapped",
                value="true",
                data_type="boolean",
                description="Indicates initial governance taxonomy has been bootstrapped. CMS is persistent source of truth.",
            )
            db.add(setting)
        else:
            setting.value = "true"
        db.commit()
    except Exception as exc:
        db.rollback()
        logger.debug(f"Could not persist governance.taxonomy_bootstrapped setting: {exc}")


def seed_all(
    db: Session,
    seed_authorities: bool = True,
    seed_categories: bool = True,
    seed_subjects: bool = True,
) -> Dict[str, Any]:
    r_count, p_count = seed_roles_and_permissions(db)
    pillars_seeded = seed_default_pillars(db)
    results: Dict[str, Any] = {
        "roles": r_count,
        "permissions": p_count,
        "pillars_seeded": pillars_seeded,
    }
    if seed_authorities:
        from app.services.authority_seed_service import seed_institutional_authorities
        auth_results = seed_institutional_authorities(db, strict_15_slots=False, overwrite_existing=False)
        results["authorities"] = auth_results
    if seed_categories:
        try:
            from app.modules.atharva_veda.nivaran.services.category_seed_service import seed_nivaran_categories
            cat_results = seed_nivaran_categories(db)
            results["categories"] = cat_results
        except Exception as e:
            logger.warning(f"Category seeding note: {e}")
    if seed_subjects:
        try:
            from app.modules.atharva_veda.nivaran.services.subject_seed_service import seed_nivaran_subjects_and_clusters
            subj_results = seed_nivaran_subjects_and_clusters(db, force_realign=False)
            results["subjects"] = subj_results
        except Exception as e:
            logger.warning(f"Subject seeding note: {e}")

    # Synchronize Institutional Directory into SAMIKSHA ResearchAuthor index
    try:
        from app.modules.sama_veda.services.directory_sync_service import InstitutionalDirectorySyncService
        sync_results = InstitutionalDirectorySyncService.sync_institutional_directory(db)
        results["institutional_directory_sync"] = sync_results
    except Exception as e:
        logger.warning(f"Institutional Directory sync note: {e}")

    # Mark governance taxonomy as bootstrapped so CMS remains persistent source of truth
    mark_governance_bootstrapped(db)

    return results


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="VYASA Core Database Seeder")
    parser.add_argument("--authorities", action="store_true", help="Seed institutional authorities from env/manifest")
    parser.add_argument("--manifest", type=str, help="Path to authority manifest JSON file")
    parser.add_argument("--non-strict", action="store_true", help="Allow partial authority manifest for testing")
    args = parser.parse_args()

    with SessionLocal() as session:
        if args.manifest:
            from app.services.authority_seed_service import load_manifest_from_file, seed_institutional_authorities
            seed_roles_and_permissions(session)
            seed_default_pillars(session)
            specs = load_manifest_from_file(args.manifest, strict_15_slots=not args.non_strict)
            res = seed_institutional_authorities(session, specs=specs, strict_15_slots=not args.non_strict)
            print(f"Seed with manifest completed successfully: {res}")
        elif args.authorities:
            from app.services.authority_seed_service import seed_institutional_authorities
            seed_roles_and_permissions(session)
            seed_default_pillars(session)
            res = seed_institutional_authorities(session, strict_15_slots=not args.non_strict)
            print(f"Authority seed completed successfully: {res}")
        else:
            results = seed_all(session)
            print(f"Seed completed successfully: {results}")


