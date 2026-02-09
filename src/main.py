import argparse
import json
import logging
import os
from datetime import datetime
from typing import Any, Dict

from crewai import Crew

from src.agents import build_scene_stylist, build_story_director
from src.tasks import build_director_task, build_stylist_task, build_expand_task
from src.utils import get_openai_api_key


# Narrative pace for 120s output target.
WORDS_PER_SECOND = 2.2
# Retry once if the model returns invalid JSON or too-short output.
MAX_ATTEMPTS = 2


def configure_logging() -> logging.Logger:
    """Configure production-style logging output."""
    level = os.getenv("LOG_LEVEL", "INFO").upper()
    logging.basicConfig(
        level=level,
        format=(
            "%(asctime)s %(levelname)s %(name)s "
            "[%(filename)s:%(lineno)d] %(message)s"
        ),
    )
    return logging.getLogger("short_story_agent")


def estimate_min_words(duration_seconds: int) -> int:
    """Estimate minimum word count for the target duration."""
    return int(duration_seconds * WORDS_PER_SECOND)


def count_words(text: str) -> int:
    """Count words in a narration line."""
    return len([t for t in text.strip().split() if t])


def total_narration_words(data: Dict[str, Any]) -> int:
    """Sum narration words across all scenes."""
    scenes = data.get("scenes", [])
    words = 0
    for scene in scenes:
        narration = scene.get("narration", "")
        words += count_words(narration)
    return words


def validate_schema(data: Dict[str, Any]) -> None:
    """Basic schema validation for required fields and types."""
    if "scenes" not in data or not isinstance(data["scenes"], list):
        raise ValueError("Invalid output: 'scenes' must be a list.")
    for scene in data["scenes"]:
        if not isinstance(scene, dict):
            raise ValueError("Invalid output: each scene must be an object.")
        required = ["line", "narration", "characters", "background", "context"]
        for key in required:
            if key not in scene:
                raise ValueError(f"Invalid output: missing '{key}' in scene.")
        if not isinstance(scene.get("characters"), list):
            raise ValueError("Invalid output: 'characters' must be a list.")


def _coerce_raw_text(raw: Any) -> str:
    """Normalize CrewAI outputs into a JSON-parsable string."""
    if isinstance(raw, (str, bytes, bytearray)):
        return raw.decode() if isinstance(raw, (bytes, bytearray)) else raw
    for attr in ("raw", "output", "content", "text"):
        if hasattr(raw, attr):
            value = getattr(raw, attr)
            if isinstance(value, (str, bytes, bytearray)):
                return value.decode() if isinstance(value, (bytes, bytearray)) else value
    return str(raw)


def _extract_json(raw: Any) -> Dict[str, Any]:
    """Parse JSON from raw model output, handling common wrappers."""
    raw_text = _coerce_raw_text(raw)
    try:
        return json.loads(raw_text)
    except json.JSONDecodeError:
        pass

    stripped = raw_text.strip()
    if stripped.startswith("```"):
        stripped = stripped.strip("`").strip()
        if stripped.lower().startswith("json"):
            stripped = stripped[4:].strip()
    first = stripped.find("{")
    last = stripped.rfind("}")
    if first == -1 or last == -1 or last <= first:
        raise ValueError("No JSON object found in output.")
    return json.loads(stripped[first:last + 1])


def run_story_generation(
    genre: str,
    theme: str,
    setting: str,
    duration_min: int,
    max_scenes: int,
    llm: str,
    verbose: bool,
) -> Dict[str, Any]:
    """Run the CrewAI task and validate JSON output."""
    min_words = estimate_min_words(duration_min)
    director = build_story_director(llm=llm, verbose=verbose)
    stylist = build_scene_stylist(llm=llm, verbose=verbose)
    director_task = build_director_task(
        agent=director,
        genre=genre,
        theme=theme,
        setting=setting,
        min_words=min_words,
        duration_min=duration_min,
        max_scenes=max_scenes,
    )
    stylist_task = build_stylist_task(
        agent=stylist,
        max_scenes=max_scenes,
        duration_min=duration_min,
        context=[director_task],
    )

    # Two-stage crew: director drafts narration, stylist adds visuals.
    crew = Crew(agents=[director, stylist], tasks=[director_task, stylist_task])
    raw = crew.kickoff()

    try:
        data = _extract_json(raw)
        validate_schema(data)
        if total_narration_words(data) < min_words:
            prior_json = json.dumps(data, indent=2)
            expand_task = build_expand_task(
                agent=stylist,
                prior_json=prior_json,
                min_words=min_words,
                max_scenes=max_scenes,
                duration_min=duration_min,
            )
            expand_crew = Crew(agents=[stylist], tasks=[expand_task])
            expanded_raw = expand_crew.kickoff()
            data = _extract_json(expanded_raw)
            validate_schema(data)
            if total_narration_words(data) < min_words:
                raise ValueError("Output too short for requested duration.")
        return data
    except Exception as exc:
        os.makedirs("outputs", exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        out_path = os.path.join("outputs", f"failed_raw_{ts}.txt")
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(_coerce_raw_text(raw))
        raise ValueError(
            f"Output was invalid or too short. Raw output saved to {out_path}. Error: {exc}"
        )


def main() -> None:
    """Parse args, generate story, and save output JSON."""
    logger = configure_logging()
    parser = argparse.ArgumentParser(description="short_story_agent (CrewAI)")
    parser.add_argument("--genre", default="adventure")
    parser.add_argument("--theme", default="an unexpected friendship")
    parser.add_argument("--setting", default="a small town at the edge of a forest")
    parser.add_argument("--duration-min", type=int, default=120)
    parser.add_argument("--max-scenes", type=int, default=12)
    parser.add_argument("--llm", default="gpt-4o-mini")
    parser.add_argument(
        "--openai-base-url",
        default="https://api.openai.com/v1",
        help="Override OpenAI API base URL if needed.",
    )
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()

    # Ensure API key is present before invoking the model.
    os.environ["OPENAI_API_KEY"] = get_openai_api_key()
    # Respect CLI override or fall back to env/default base URL.
    base_url = args.openai_base_url
    os.environ["OPENAI_BASE_URL"] = base_url
    os.environ["OPENAI_API_BASE"] = base_url

    last_error = None
    for _ in range(MAX_ATTEMPTS):
        try:
            logger.info(
                "Starting story generation",
                extra={
                    "genre": args.genre,
                    "theme": args.theme,
                    "setting": args.setting,
                    "duration_min": args.duration_min,
                    "max_scenes": args.max_scenes,
                    "llm": args.llm,
                },
            )
            data = run_story_generation(
                genre=args.genre,
                theme=args.theme,
                setting=args.setting,
                duration_min=args.duration_min,
                max_scenes=args.max_scenes,
                llm=args.llm,
                verbose=args.verbose,
            )
            os.makedirs("outputs", exist_ok=True)
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            out_path = os.path.join("outputs", f"story_{ts}.json")
            with open(out_path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
            logger.info("Story generated successfully")
            logger.info("Output saved to %s", out_path)
            print(json.dumps(data, indent=2))
            return
        except Exception as exc:
            last_error = exc
            logger.exception("Story generation failed")

    raise SystemExit(f"Failed to generate valid output: {last_error}")


if __name__ == "__main__":
    main()
