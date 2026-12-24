"""Creates the first founder (BR-002). Run it with: uv run python -m scripts.create_founder"""

import asyncio
import sys
from getpass import getpass

from pydantic import ValidationError
from sqlalchemy import func

from config.database import Database
from config.env import get_env
from helpers.passwords import Passwords
from models.account import Account, Role
from repositories.account_repository import AccountRepository
from repositories.transaction import Transaction
from schemas.auth import RegisterInput

FIELD_NAMES = {"name": "nome", "email": "e-mail", "password": "senha"}


async def create_founder(database: Database, data: RegisterInput) -> str | None:
    """Returns why it was refused, or None when the account was created."""
    async with database.sessions() as session:
        accounts = AccountRepository(session)
        if await accounts.lock_active_founders():
            return "Já existe um fundador. Ele pode dar esse papel a outra conta."
        if await accounts.find_open_by_email(data.email) is not None:
            return "Já existe uma conta com esse e-mail."
        password_hash = await Passwords().hash(data.password)
        await accounts.add(
            Account(
                name=data.name,
                email=data.email,
                password_hash=password_hash,
                role=Role.FOUNDER,
                email_verified_at=func.now(),
            )
        )
        await Transaction(session).commit()
    return None


async def save(data: RegisterInput) -> str | None:
    database = Database(get_env().database_url.get_secret_value())
    try:
        return await create_founder(database, data)
    finally:
        await database.close()


def main() -> None:
    name, email = input("Nome: "), input("E-mail: ")
    password = getpass("Senha (não aparece enquanto você digita): ")
    if password != getpass("Repita a senha: "):
        sys.exit("As senhas são diferentes.")
    try:
        data = RegisterInput(name=name, email=email, password=password)
    except ValidationError as error:
        wrong = [FIELD_NAMES[str(item["loc"][0])] for item in error.errors()]
        sys.exit(
            f"Confira: {', '.join(wrong)}. A senha precisa de 8 ou mais caracteres, com "
            "maiúscula, minúscula, número e caractere especial."
        )

    refusal = asyncio.run(save(data), loop_factory=asyncio.SelectorEventLoop)
    if refusal:
        sys.exit(refusal)
    print("Fundador criado.")


if __name__ == "__main__":
    main()
