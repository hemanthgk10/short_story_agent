from crewai import Agent


def build_story_director(llm: str, verbose: bool) -> Agent:
    """Create the narrative-focused agent."""
    return Agent(
        role="Story Director",
        goal=(
            "Create a 60s+ story with clear beats and emotional momentum, "
            "structured as short, single-sentence narration lines."
        ),
        backstory=(
            "You are a narrative designer who crafts tight, visual stories "
            "with strong pacing, escalating stakes, and satisfying or moral endings."
        ),
        llm=llm,
        verbose=verbose,
    )


def build_scene_stylist(llm: str, verbose: bool) -> Agent:
    """Create the visual-instruction agent."""
    return Agent(
        role="Scene Stylist",
        goal=(
            "Translate each narration line into AI video generator instructions "
            "including character appearance, expression, clothing, background, "
            "and context."
        ),
        backstory=(
            "You specialize in visual storytelling for generative video, "
            "ensuring each line has clear characters and scene detail."
        ),
        llm=llm,
        verbose=verbose,
    )
