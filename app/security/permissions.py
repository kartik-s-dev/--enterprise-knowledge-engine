from enum import Enum


class UserRole(str, Enum):
    EMPLOYEE = "employee"
    INCIDENT_RESPONDER = "incident_responder"


class AccessLevel(str, Enum):
    PUBLIC = "public"
    INTERNAL = "internal"
    RESTRICTED = "restricted"


ROLE_ACCESS = {
    UserRole.EMPLOYEE: {
        AccessLevel.PUBLIC,
        AccessLevel.INTERNAL,
    },
    UserRole.INCIDENT_RESPONDER: {
        AccessLevel.PUBLIC,
        AccessLevel.INTERNAL,
        AccessLevel.RESTRICTED,
    },
}


def can_access(role: UserRole, access_level: AccessLevel) -> bool:
    if not isinstance(role, UserRole):
        return False

    if not isinstance(access_level, AccessLevel):
        return False

    return access_level in ROLE_ACCESS.get(role, set())
