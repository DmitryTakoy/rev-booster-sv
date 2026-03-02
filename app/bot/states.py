from __future__ import annotations

from aiogram.fsm.state import State, StatesGroup


class OnboardingState(StatesGroup):
    waiting_for_key = State()


class ControllerState(StatesGroup):
    searching = State()


class SettingsWizardState(StatesGroup):
    max_up = State()
    max_down = State()


class FeedbackState(StatesGroup):
    waiting_why_text = State()
    waiting_useful_phrase = State()
