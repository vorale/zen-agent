"""Timed prompt with countdown and auto-select on timeout"""

import asyncio
import sys
from dataclasses import dataclass
from typing import Optional

from prompt_toolkit import PromptSession
from prompt_toolkit.patch_stdout import patch_stdout


@dataclass
class TimedPromptResult:
    """Result of a timed prompt"""
    answer: str
    option_index: Optional[int]  # None if custom input
    was_timeout: bool
    was_custom: bool


# ANSI escape codes for terminal control
CLEAR_LINE = "\033[2K"
MOVE_UP = "\033[1A"
HIDE_CURSOR = "\033[?25l"
SHOW_CURSOR = "\033[?25h"
CYAN = "\033[36m"
YELLOW = "\033[33m"
GREEN = "\033[32m"
RED = "\033[31m"
BOLD = "\033[1m"
DIM = "\033[2m"
RESET = "\033[0m"


def format_countdown(seconds: int) -> str:
    """Format countdown with color based on urgency"""
    if seconds > 20:
        color = GREEN
    elif seconds > 10:
        color = YELLOW
    else:
        color = RED
    return f"{color}{BOLD}[{seconds}s]{RESET}"


async def timed_prompt(
    question: str,
    options: list[str],
    timeout: int = 30,
    default_option: int = 0
) -> TimedPromptResult:
    """
    Display a question with options and countdown timer.
    
    Args:
        question: The clarifying question to ask
        options: List of 3 options to choose from
        timeout: Seconds before auto-selecting default (default: 30)
        default_option: Index of option to auto-select on timeout (default: 0)
    
    Returns:
        TimedPromptResult with the selected answer
    """
    # Display question and options
    print(f"\n{CYAN}{BOLD}❓ {question}{RESET}")
    print()
    for i, opt in enumerate(options):
        default_marker = f" {DIM}(default){RESET}" if i == default_option else ""
        print(f"  {BOLD}{i + 1}.{RESET} {opt}{default_marker}")
    print(f"\n  {DIM}Or type your own answer...{RESET}")
    print()
    
    # Create prompt session
    session = PromptSession()
    
    # Shared state
    result: Optional[TimedPromptResult] = None
    remaining = timeout
    input_task: Optional[asyncio.Task] = None
    
    async def countdown_display():
        """Update countdown timer display"""
        nonlocal remaining
        while remaining > 0 and result is None:
            # Print countdown on same line
            sys.stdout.write(f"\r{format_countdown(remaining)} Enter choice (1-3) or custom: ")
            sys.stdout.flush()
            await asyncio.sleep(1)
            remaining -= 1
        
        # Clear the countdown line when done
        sys.stdout.write(f"\r{CLEAR_LINE}")
        sys.stdout.flush()
    
    async def get_input():
        """Get user input with prompt_toolkit"""
        nonlocal result
        try:
            with patch_stdout():
                # Move cursor to input position
                user_input = await session.prompt_async(
                    f"{format_countdown(remaining)} Enter choice (1-3) or custom: "
                )
            
            user_input = user_input.strip()
            
            if not user_input:
                # Empty input = default
                result = TimedPromptResult(
                    answer=options[default_option],
                    option_index=default_option,
                    was_timeout=False,
                    was_custom=False
                )
            elif user_input in ["1", "2", "3"]:
                idx = int(user_input) - 1
                if idx < len(options):
                    result = TimedPromptResult(
                        answer=options[idx],
                        option_index=idx,
                        was_timeout=False,
                        was_custom=False
                    )
            else:
                # Custom input
                result = TimedPromptResult(
                    answer=user_input,
                    option_index=None,
                    was_timeout=False,
                    was_custom=True
                )
        except (EOFError, KeyboardInterrupt):
            # User cancelled - use default
            result = TimedPromptResult(
                answer=options[default_option],
                option_index=default_option,
                was_timeout=False,
                was_custom=False
            )
    
    # Run countdown and input concurrently
    countdown_task = asyncio.create_task(countdown_display())
    input_task = asyncio.create_task(get_input())
    
    try:
        # Wait for either input or timeout
        done, pending = await asyncio.wait(
            [input_task, countdown_task],
            timeout=timeout,
            return_when=asyncio.FIRST_COMPLETED
        )
        
        # Cancel pending tasks
        for task in pending:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
        
        # Check if we got a result from input
        if result is not None:
            print(f"  {GREEN}✓ Selected: {result.answer}{RESET}")
            return result
        
        # Timeout - auto-select default
        print(f"\r{CLEAR_LINE}", end="")
        print(f"  {YELLOW}⏱️  Timeout - auto-selecting: {options[default_option]}{RESET}")
        
        return TimedPromptResult(
            answer=options[default_option],
            option_index=default_option,
            was_timeout=True,
            was_custom=False
        )
        
    except Exception as e:
        # Fallback to default on any error
        print(f"  {RED}Error: {e} - using default{RESET}")
        return TimedPromptResult(
            answer=options[default_option],
            option_index=default_option,
            was_timeout=True,
            was_custom=False
        )
