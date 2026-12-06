from ninja import Schema


class UserOut(Schema):
    id: int
    username: str
    first_name: str = ""
    last_name: str = ""
    timezone: str
    avatar_url: str | None = None


class UserPatchIn(Schema):
    first_name: str | None = None
    last_name: str | None = None
    timezone: str | None = None


class ImpersonateUserOut(Schema):
    id: int
    username: str
    email: str = ""
    first_name: str = ""
    last_name: str = ""
    full_name: str
    avatar_url: str | None = None

    @staticmethod
    def resolve_full_name(obj) -> str:
        return obj.get_full_name()


class AvatarOut(Schema):
    avatar_url: str | None
