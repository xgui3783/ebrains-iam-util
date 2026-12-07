import requests
from dataclasses import dataclass
from typing import Literal, ClassVar
import sys

from .users import User
from .config import wiki_endpoint, idm_endpoint
from .common import camel_to_snake, decode_jwt, NONE_SENTINEL

TYPE_ROLE = Literal["administrator", "editor", "viewer"]
possible_roles = (
    "administrator",
    "editor",
    "viewer",
)


@dataclass
class Collab:
    name: str
    title: str
    description: str

    id: str = NONE_SENTINEL
    is_public: bool = NONE_SENTINEL
    is_member: bool = NONE_SENTINEL
    has_drive: bool = NONE_SENTINEL
    has_bucket: bool = NONE_SENTINEL
    link: str = NONE_SENTINEL
    create_date: int = NONE_SENTINEL
    drive_repository_id: str = NONE_SENTINEL
    nb_like: int = NONE_SENTINEL
    owner: str = NONE_SENTINEL

    _session: ClassVar[requests.Session] = requests.Session()

    @classmethod
    def from_json(cls, json_obj: dict):
        return cls(**{camel_to_snake(key): value for key, value in json_obj.items()})

    @property
    def base_url(self):
        return f"{wiki_endpoint}/rest/v1/collabs/{self.name}"

    def list_teams(self, role: TYPE_ROLE, *, token: str):
        assert role in possible_roles, f"{role=!r} must be in {possible_roles}"

        resp = self._session.get(
            f"{idm_endpoint}/teams/{self.name}/{role}",
            headers={"Authorization": f"bearer {token}"},
        )
        resp.raise_for_status()
        users = resp.json().get("users", [])
        return {"users": [User.from_json(user) for user in users]}

    def add_team(
        self,
        username: str,
        role: TYPE_ROLE,
        *,
        is_service_account: bool = False,
        token: str,
    ):
        """Adding a user to this collab with the specified role

        Args:
            username: str username of the user. Can use OIDC client-id, but the is_service_account flag must be set to true
            role: str one of administrator, editor, viewer
            is_service_account: bool set if the username point to an OIDC client (for client credential flow)
            token: str bearer token needed to authenticate the request"""
        assert role in possible_roles, f"{role=!r} must be in {possible_roles}"

        if is_service_account:
            username = f"service-account-{username}"

        resp = self._session.put(
            f"{idm_endpoint}/teams/{self.name}/{role}/users/{username}",
            headers={"Authorization": f"bearer {token}"},
        )

        resp.raise_for_status()
        print(
            f"Adding user {username} to collab {self.name} as role {role} successful!",
            file=sys.stderr,
        )

    def remove_team(
        self,
        username: str,
        role: TYPE_ROLE,
        *,
        is_service_account: bool = False,
        token: str,
    ):
        """Removing a user to this collab with the specified role

        Args:
            username: str username of the user. Can use OIDC client-id, but the is_service_account flag must be set to true
            role: str one of administrator, editor, viewer
            is_service_account: bool set if the username point to an OIDC client (for client credential flow)
            token: str bearer token needed to authenticate the request"""
        assert role in possible_roles, f"{role=!r} must be in {possible_roles}"

        if is_service_account:
            username = f"service-account-{username}"

        resp = self._session.delete(
            f"{idm_endpoint}/teams/{self.name}/{role}/users/{username}",
            headers={"Authorization": f"bearer {token}"},
        )
        resp.raise_for_status()
        print(
            f"Deleting user {username} from collab {self.name} as role {role} successful!",
            file=sys.stderr,
        )


def get_collab(collab_id: str, *, token: str):
    resp = requests.get(
        f"{idm_endpoint}/teams/{collab_id}",
        headers={"Authorization": f"bearer {token}"},
    )
    resp.raise_for_status()
    return Collab.from_json(resp.json())


def finditer_collab(*, token: str):
    _, body = decode_jwt(token)

    username = body.get("preferred_username")
    if not username:
        raise RuntimeError(f"username not defined in the token")

    resp = requests.get(
        f"{idm_endpoint}/teams",
        params={"username": username},
        headers={"Authorization": f"bearer {token}"},
    )
    resp.raise_for_status()
    data = resp.json()
    yield from [Collab.from_json(datum) for datum in data]
