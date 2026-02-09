from crewai import Task


def build_director_task(
    agent,
    genre: str,
    theme: str,
    setting: str,
    min_words: int,
    duration_min: int,
    max_scenes: int,
) -> Task:
    """Build the Story Director task to draft narration lines."""
    description = (
        "Write a story script intended for AI video generation. "
        "Return JSON only (no markdown, no code fences). The story must be at least "
        f"{min_words} words total to ensure 60s+ narration. "
        "Each scene line must be a single sentence in the 'narration' field. "
        "Do not include character styling or backgrounds yet. "
        f"Genre: {genre}. Theme: {theme}. Setting: {setting}. "
        f"Keep the number of scenes <= {max_scenes}."
    )

    expected_output = """
Output JSON with this schema:
{
  "title": "<short, punchy title>",
  "duration_seconds_min": <duration_seconds_min>,
  "scenes": [
    {
      "line": 1,
      "narration": "Single sentence narration line."
    }
  ]
}
"""
    expected_output = expected_output.replace(
        "<duration_seconds_min>", str(duration_min)
    )

    return Task(
        description=description,
        expected_output=expected_output,
        agent=agent,
    )


def build_stylist_task(
    agent, max_scenes: int, duration_min: int, context: list[Task]
) -> Task:
    """Build the Scene Stylist task to add visuals to narration lines."""
    description = (
        "Transform the director's narration into AI video generator instructions. "
        "Return JSON only (no markdown, no code fences). Preserve the title and narration lines, and add character "
        "appearance, expression, clothing, background, and context per line. "
        "Keep the number of scenes <= "
        f"{max_scenes}."
    )

    expected_output = """
Output JSON with this schema:
{
  "title": "<short, punchy title>",
  "duration_seconds_min": <duration_seconds_min>,
  "scenes": [
    {
      "line": 1,
      "narration": "Single sentence narration line.",
      "characters": [
        {
          "name": "Character name",
          "appearance": "Physical description",
          "expression": "Expression or emotion",
          "clothing": "Clothing details"
        }
      ],
      "background": "Scene background",
      "context": "What is happening in this line",
      "camera": "Optional camera or shot suggestion"
    }
  ]
}
"""
    expected_output = expected_output.replace(
        "<duration_seconds_min>", str(duration_min)
    )

    return Task(
        description=description,
        expected_output=expected_output,
        agent=agent,
        context=context,
    )


def build_expand_task(
    agent,
    prior_json: str,
    min_words: int,
    max_scenes: int,
    duration_min: int,
) -> Task:
    """Expand an existing story to meet the minimum word count."""
    description = (
        "You will receive a JSON story that is too short. Expand the narration "
        "to reach at least "
        f"{min_words} total words across all narration lines. "
        "Keep the story coherent and preserve existing scenes, but you may add "
        "new scenes if needed. Each narration must remain a single sentence. "
        "Return JSON only (no markdown, no code fences). "
        f"Keep the number of scenes <= {max_scenes}. "
        f"Set duration_seconds_min to {duration_min}. "
        "Here is the current JSON:"
        f"\n{prior_json}"
    )

    expected_output = """
Output JSON with this schema:
{
  "title": "<short, punchy title>",
  "duration_seconds_min": <duration_seconds_min>,
  "scenes": [
    {
      "line": 1,
      "narration": "Single sentence narration line.",
      "characters": [
        {
          "name": "Character name",
          "appearance": "Physical description",
          "expression": "Expression or emotion",
          "clothing": "Clothing details"
        }
      ],
      "background": "Scene background",
      "context": "What is happening in this line",
      "camera": "Optional camera or shot suggestion"
    }
  ]
}
"""
    expected_output = expected_output.replace(
        "<duration_seconds_min>", str(duration_min)
    )

    return Task(
        description=description,
        expected_output=expected_output,
        agent=agent,
    )
