from enum import Enum


class EntityType(str, Enum):
    SERVICE = "Service"
    TEAM = "Team"
    INCIDENT = "Incident"


class RelationshipType(str, Enum):
    OWNED_BY = "OWNED_BY"
    DEPENDS_ON = "DEPENDS_ON"
    AFFECTS = "AFFECTS"