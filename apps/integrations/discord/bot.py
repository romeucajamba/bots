"""Thin Discord interface. Validates the interaction, delegates to services."""

import logging
from datetime import date

import discord
from asgiref.sync import sync_to_async
from django.conf import settings

from apps.core.state_machine import InvalidTransition
from apps.dailys.services import (
    DailyInput,
    DailyValidationError,
    NotEligible,
    member_for_discord_user,
    submit_daily,
)

logger = logging.getLogger(__name__)

PREFIX = "daily:open:"


class DailyModal(discord.ui.Modal, title="Daily"):
    completed = discord.ui.TextInput(
        label="Trabalho realizado", style=discord.TextStyle.paragraph, max_length=2000
    )
    priorities = discord.ui.TextInput(
        label="Próximas prioridades",
        style=discord.TextStyle.paragraph,
        required=False,
        max_length=2000,
    )
    blocker = discord.ui.TextInput(
        label="Bloqueio (NONE, NEEDS_HELP ou BLOCKED)", default="NONE", max_length=12
    )
    notes = discord.ui.TextInput(
        label="Notas para a equipa",
        style=discord.TextStyle.paragraph,
        required=False,
        max_length=1000,
    )

    def __init__(self, work_date: date) -> None:
        super().__init__()
        self.work_date = work_date

    async def on_submit(self, interaction: discord.Interaction) -> None:
        data = DailyInput(
            completed_work=self.completed.value,
            next_priorities=self.priorities.value,
            blocker_status=self.blocker.value.strip().upper() or "NONE",
            team_notes=self.notes.value,
        )
        try:
            member = await sync_to_async(member_for_discord_user)(interaction.user.id)
            await sync_to_async(submit_daily)(member, self.work_date, data)
        except NotEligible:
            await interaction.response.send_message(
                "Não estás associado ao sistema.", ephemeral=True
            )
        except (DailyValidationError, InvalidTransition) as exc:
            await interaction.response.send_message(
                f"Não foi possível guardar: {exc}", ephemeral=True
            )
        else:
            await interaction.response.send_message("Daily guardado. Obrigado!", ephemeral=True)


class OpsBot(discord.Client):
    def __init__(self) -> None:
        super().__init__(intents=discord.Intents.none())

    async def on_interaction(self, interaction: discord.Interaction) -> None:
        if interaction.type is not discord.InteractionType.component:
            return
        custom_id = (interaction.data or {}).get("custom_id", "")
        if not custom_id.startswith(PREFIX):
            return
        guild_id = settings.DISCORD_GUILD_ID
        if guild_id and interaction.guild_id not in (None, guild_id):
            return
        try:
            work_date = date.fromisoformat(custom_id.removeprefix(PREFIX))
        except ValueError:
            return
        await interaction.response.send_modal(DailyModal(work_date))
