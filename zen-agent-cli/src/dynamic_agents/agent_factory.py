"""Dynamic Agent Factory - Creates specialized agents following PromptX/Nuwa methodology"""

import json
import logging
import time
from pathlib import Path
from typing import List, Optional, TYPE_CHECKING
from strands import Agent

if TYPE_CHECKING:
    from src.session.zen_session_manager import ZenSessionManager

# Configure logger for this module
logger = logging.getLogger(__name__)

# Import role_creator components for DPML parsing, printing, and rendering
# Support both direct import (when src is in path) and src-prefixed import
try:
    from role_creator import (
        RoleLoader,
        DPMLParser,
        DPMLPrinter,
        SemanticRenderer,
        ResourceManager,
        ParsedRole,
        TagContent,
        ResourceNotFoundError,
        ParseError,
    )
except ImportError:
    from src.role_creator import (
        RoleLoader,
        DPMLParser,
        DPMLPrinter,
        SemanticRenderer,
        ResourceManager,
        ParsedRole,
        TagContent,
        ResourceNotFoundError,
        ParseError,
    )

# Path to local resources (primary - self-contained)
LOCAL_RESOURCES_PATH = Path(__file__).parent.parent / "resources"

# Path to PromptX package resources (fallback - if PromptX submodule exists)
PROMPTX_RESOURCES_PATH = (
    Path(__file__).parent.parent.parent
    / "PromptX"
    / "packages"
    / "resource"
    / "resources"
)


def get_package_resources_path() -> Path:
    """Get the path to package resources, preferring local over PromptX.

    Returns:
        Path to resources directory (local if exists, otherwise PromptX)
    """
    # Prefer local resources (self-contained)
    if LOCAL_RESOURCES_PATH.exists():
        nuwa_path = LOCAL_RESOURCES_PATH / "role" / "nuwa" / "nuwa.role.md"
        if nuwa_path.exists():
            logger.debug("Using local resources path: %s", LOCAL_RESOURCES_PATH)
            return LOCAL_RESOURCES_PATH

    # Fall back to PromptX submodule
    if PROMPTX_RESOURCES_PATH.exists():
        nuwa_path = PROMPTX_RESOURCES_PATH / "role" / "nuwa" / "nuwa.role.md"
        if nuwa_path.exists():
            logger.debug("Using PromptX resources path: %s", PROMPTX_RESOURCES_PATH)
            return PROMPTX_RESOURCES_PATH

    # Default to local (will fail gracefully with fallback prompt)
    logger.warning(
        "No resources path found, Nuwa will use fallback prompt. "
        "Checked: %s, %s",
        LOCAL_RESOURCES_PATH,
        PROMPTX_RESOURCES_PATH,
    )
    return LOCAL_RESOURCES_PATH


class DynamicAgentFactory:
    """Factory for creating dynamic agents with PromptX/Nuwa-style role structure.

    Supports optional ZenSessionManager integration for session persistence.
    """

    def __init__(
        self,
        base_model,
        workspace_dir: str = ".",
        tools: List = None,
        session_manager: Optional["ZenSessionManager"] = None,
    ):
        """Initialize the agent factory.

        Args:
            base_model: The base model for agent creation
            workspace_dir: Working directory for subagent artifacts
            tools: List of tools to share with subagents
            session_manager: Optional ZenSessionManager for session persistence
        """
        self.base_model = base_model
        self.workspace_dir = Path(workspace_dir)
        self.tools = tools or []
        self.session_manager = session_manager
        self.subagents_dir = self.workspace_dir / ".subagents"
        self.subagents_dir.mkdir(exist_ok=True)

        # Initialize role_creator components
        self.parser = DPMLParser()
        self.printer = DPMLPrinter()
        self.renderer = SemanticRenderer(render_mode="semantic")

        # Nuwa agent will be lazily initialized when needed
        self._nuwa: Optional[Agent] = None

    def _get_nuwa_agent(self) -> Agent:
        """Get or create the role generator agent.

        For programmatic role generation, we use a simplified prompt
        optimized for direct generation rather than the full Nuwa role
        which is designed for interactive dialogue.

        Returns:
            Configured Strands Agent for role generation
        """
        if self._nuwa is not None:
            return self._nuwa

        # Use the direct generation prompt (not interactive Nuwa)
        # The full Nuwa role is designed for dialogue-based creation
        # which doesn't fit programmatic subagent generation
        role_generator_prompt = self._get_role_generator_prompt()

        logger.info("Creating role generator agent for programmatic generation")

        self._nuwa = Agent(
            model=self.base_model,
            system_prompt=role_generator_prompt,
            callback_handler=None  # Disable streaming output
        )
        return self._nuwa

    def _get_role_generator_prompt(self) -> str:
        """Get the role generator prompt optimized for direct generation.

        This prompt is designed for programmatic role generation,
        not interactive dialogue. It instructs the model to generate
        complete DPML content directly without asking questions.
        """
        return """You are a Role Generator following PromptX/DPML methodology.

## Your Task
Generate AI role definitions in DPML format. Output ONLY the DPML content.
Do NOT ask questions or start dialogues. Generate directly from the requirements.

## DPML Three-Layer Architecture
1. **Personality** (<personality>): Core identity, expertise, thinking approach
2. **Principle** (<principle>): Workflows, guidelines, step-by-step processes
3. **Knowledge** (<knowledge>): Capabilities and domain-specific information

## Output Format
Always output complete DPML with these sections:

<role>
<personality>
# [Role ID] - [Role Title]
[3-5 sentences about identity and expertise]
</personality>

<principle>
## Workflow
[5-8 numbered steps for the role's process]
</principle>

<knowledge>
## Capabilities
[List capabilities as bullet points]
</knowledge>
</role>

<thought>
<exploration>
[3-5 key questions this role considers when working]
</exploration>
</thought>

<execution>
<process>
[Step-by-step execution workflow with numbered steps]
</process>
</execution>

## Rules
- Generate content DIRECTLY without asking questions
- Keep personality under 10 lines
- Keep principle workflow clear and actionable
- Always include thought and execution sections
- Use markdown formatting within tags
- Output valid DPML that can be parsed"""

    def _try_load_existing_role(self, agent_id: str) -> Optional[str]:
        """Try to load an existing role from subagents directory.

        Configures ResourceManager with the subagent directory as project_path
        and uses RoleLoader to load and render the role.

        Args:
            agent_id: The identifier of the agent to load

        Returns:
            The rendered role content if found, None otherwise
        """
        agent_dir = self.subagents_dir / agent_id

        if not agent_dir.exists():
            logger.debug("Agent directory does not exist: %s", agent_dir)
            return None

        # Configure ResourceManager with subagent directory as project_path
        logger.info("Loading existing role for agent_id=%s from %s", agent_id, agent_dir)
        resource_manager = ResourceManager(project_path=agent_dir)
        loader = RoleLoader(resource_manager, self.parser, self.renderer)

        try:
            loaded_role = loader.load_role(agent_id)
            logger.info(
                "Successfully loaded existing role for agent_id=%s, "
                "references_loaded=%d",
                agent_id,
                loaded_role.references_loaded,
            )
            return loaded_role.content
        except ResourceNotFoundError as e:
            logger.warning(
                "Failed to load existing role for agent_id=%s: %s", agent_id, e
            )
            return None

    async def create_agent(
        self, agent_id: str, role_description: str, capabilities: List[str]
    ) -> Agent:
        """Create a dynamic agent, loading existing role or generating new one.

        Args:
            agent_id: Unique identifier for the agent
            role_description: Description of the agent's role
            capabilities: List of capabilities for the agent

        Returns:
            A configured Strands Agent instance
        """
        logger.info(
            "Creating agent: agent_id=%s, role_description=%s, capabilities=%s",
            agent_id,
            role_description,
            capabilities,
        )

        # Try to load existing role first
        role_content = self._try_load_existing_role(agent_id)

        if role_content is None:
            logger.info("No existing role found, generating new role using Nuwa")
            # Generate new role using Nuwa
            generated_content = await self._nuwa_generate_role(
                agent_id, role_description, capabilities
            )

            # Save agent artifacts in PromptX directory structure
            self._save_agent_artifacts(
                agent_id, role_description, capabilities, generated_content
            )

            role_content = generated_content["full_prompt"]
        else:
            logger.info("Using existing role for agent_id=%s", agent_id)

        # Create Strands Agent with shared tools and silent callback
        # Pass session_manager if available for session persistence
        agent_kwargs = {
            "model": self.base_model,
            "system_prompt": role_content,
            "tools": self.tools,
            "callback_handler": None,  # Disable streaming output for subagents
        }

        # Add session_manager if available
        if self.session_manager:
            agent_kwargs["session_manager"] = self.session_manager
            agent_kwargs["agent_id"] = agent_id
            logger.info(
                "Agent %s will use shared session: %s",
                agent_id,
                self.session_manager.session_id,
            )

        agent = Agent(**agent_kwargs)

        logger.info("Agent created successfully: agent_id=%s", agent_id)
        return agent

    async def _nuwa_generate_role(
        self, agent_id: str, role_description: str, capabilities: List[str]
    ) -> dict:
        """Use Nuwa to generate role content following PromptX methodology.

        Nuwa is loaded via the DPML system with all references resolved.
        The generated response is parsed using DPMLParser to extract
        structured sections including optional thought and execution content.

        Args:
            agent_id: Unique identifier for the agent
            role_description: Description of the agent's role
            capabilities: List of capabilities for the agent

        Returns:
            Dictionary with personality, principle, knowledge, thought,
            execution, and full_prompt keys
        """
        caps_str = ", ".join(capabilities) if capabilities else "general analysis"

        # Explicit instruction to generate directly without dialogue
        prompt = f"""IMPORTANT: Generate the role DIRECTLY without asking questions.
Do NOT start a dialogue or ask for clarification.
Use the provided information to create the role immediately.

Create a specialized AI role with these requirements:

Role ID: {agent_id}
Role Description: {role_description}
Capabilities: {caps_str}

Generate the complete role in DPML format NOW. Output ONLY the DPML content.

<role>
<personality>
# {agent_id} - {role_description}

[Write 3-5 sentences about core identity, expertise, and thinking approach]
</personality>

<principle>
## Workflow

[Write 5-8 step workflow for this role]
</principle>

<knowledge>
## Capabilities
- {caps_str.replace(', ', chr(10) + '- ')}

[Add any domain-specific knowledge if needed]
</knowledge>
</role>

<thought>
<exploration>
[Write 3-5 key questions this role should consider when working]
</exploration>
</thought>

<execution>
<process>
[Write the step-by-step execution process]
</process>
</execution>

OUTPUT THE COMPLETE DPML CONTENT NOW. Do not ask questions."""

        nuwa = self._get_nuwa_agent()
        response = await nuwa.invoke_async(prompt)
        response_str = str(response)

        # Parse the response using DPMLParser
        sections = self._parse_dpml_response(
            response_str, agent_id, role_description, capabilities
        )

        return sections

    def _parse_dpml_response(
        self,
        response: str,
        agent_id: str,
        role_description: str,
        capabilities: List[str],
    ) -> dict:
        """Parse Nuwa's DPML response using DPMLParser.

        Uses DPMLParser to extract structured content from the response,
        including optional thought and execution sections.
        Falls back to section marker parsing if DPML parsing fails.

        Args:
            response: Raw response from Nuwa
            agent_id: The agent identifier
            role_description: Description of the agent's role
            capabilities: List of capabilities

        Returns:
            Dictionary with personality, principle, knowledge, thought,
            execution, and full_prompt keys
        """
        sections = {
            "personality": "",
            "principle": "",
            "knowledge": "",
            "thought": "",
            "execution": "",
            "full_prompt": "",
        }

        logger.debug(
            "Parsing DPML response for agent_id=%s, response_length=%d",
            agent_id,
            len(response),
        )

        # Try to parse as DPML using DPMLParser
        try:
            parsed_role = self.parser.parse_role_document(response)
            if parsed_role:
                if parsed_role.personality:
                    sections["personality"] = parsed_role.personality.full_semantics
                    logger.debug("Extracted personality section via DPML parser")
                if parsed_role.principle:
                    sections["principle"] = parsed_role.principle.full_semantics
                    logger.debug("Extracted principle section via DPML parser")
                if parsed_role.knowledge:
                    sections["knowledge"] = parsed_role.knowledge.full_semantics
                    logger.debug("Extracted knowledge section via DPML parser")
                logger.info(
                    "Successfully parsed DPML response for agent_id=%s", agent_id
                )
        except (ParseError, ValueError, AttributeError) as e:
            # Fall back to section marker parsing
            logger.warning(
                "DPML parsing failed for agent_id=%s, falling back to section "
                "markers. Error: %s",
                agent_id,
                e,
            )
            sections = self._parse_section_markers(response, sections)

        # Extract thought content from <thought> tags
        thought_content = self.parser.extract_tag_content(response, "thought")
        if thought_content:
            # Extract inner content from sub-tags like <exploration>
            exploration = self.parser.extract_tag_content(thought_content, "exploration")
            reasoning = self.parser.extract_tag_content(thought_content, "reasoning")
            inner_content = exploration or reasoning or thought_content
            sections["thought"] = inner_content.strip()
            logger.debug("Extracted thought section: %d chars", len(sections["thought"]))

        # Extract execution content from <execution> tags
        execution_content = self.parser.extract_tag_content(response, "execution")
        if execution_content:
            # Extract inner content from sub-tags like <process>
            process = self.parser.extract_tag_content(execution_content, "process")
            inner_content = process or execution_content
            sections["execution"] = inner_content.strip()
            logger.debug(
                "Extracted execution section: %d chars", len(sections["execution"])
            )

        # Ensure we have content - use fallback if parsing failed
        if not sections["personality"]:
            logger.debug(
                "No personality found via DPML, trying section markers for %s",
                agent_id,
            )
            sections = self._parse_section_markers(response, sections)

        # Still no content? Use the whole response
        if not sections["personality"]:
            logger.warning(
                "No structured content found for agent_id=%s, using raw response",
                agent_id,
            )
            sections["personality"] = response

        # Ensure personality has proper header
        if not sections["personality"].startswith("#"):
            sections["personality"] = (
                f"# {agent_id} - {role_description}\n\n{sections['personality']}"
            )

        # Ensure principle has proper structure
        if sections["principle"] and not sections["principle"].startswith("#"):
            sections["principle"] = f"## Workflow\n\n{sections['principle']}"

        # Build full prompt
        sections["full_prompt"] = self._build_full_prompt(
            agent_id, role_description, capabilities, sections
        )

        logger.info(
            "Parsed sections for agent_id=%s: personality=%d chars, "
            "principle=%d chars, knowledge=%d chars, thought=%d chars, "
            "execution=%d chars",
            agent_id,
            len(sections["personality"]),
            len(sections["principle"]),
            len(sections["knowledge"]),
            len(sections["thought"]),
            len(sections["execution"]),
        )

        return sections

    def _parse_section_markers(self, response: str, sections: dict) -> dict:
        """Parse response using section markers as fallback.

        Args:
            response: Raw response text
            sections: Existing sections dict to update

        Returns:
            Updated sections dictionary
        """
        current_section = None
        current_content = []

        for line in response.split("\n"):
            line_upper = line.strip().upper()

            if "=== PERSONALITY ===" in line_upper or line_upper.startswith(
                "PERSONALITY"
            ):
                if current_section:
                    sections[current_section] = "\n".join(current_content).strip()
                current_section = "personality"
                current_content = []
            elif "=== PRINCIPLE ===" in line_upper or line_upper.startswith(
                "PRINCIPLE"
            ):
                if current_section:
                    sections[current_section] = "\n".join(current_content).strip()
                current_section = "principle"
                current_content = []
            elif "=== KNOWLEDGE ===" in line_upper or line_upper.startswith(
                "KNOWLEDGE"
            ):
                if current_section:
                    sections[current_section] = "\n".join(current_content).strip()
                current_section = "knowledge"
                current_content = []
            elif "=== THOUGHT ===" in line_upper or line_upper.startswith("THOUGHT"):
                if current_section:
                    sections[current_section] = "\n".join(current_content).strip()
                current_section = "thought"
                current_content = []
            elif "=== EXECUTION ===" in line_upper or line_upper.startswith(
                "EXECUTION"
            ):
                if current_section:
                    sections[current_section] = "\n".join(current_content).strip()
                current_section = "execution"
                current_content = []
            elif current_section:
                current_content.append(line)

        # Save last section
        if current_section:
            sections[current_section] = "\n".join(current_content).strip()

        return sections

    def _build_full_prompt(
        self,
        agent_id: str,
        role_description: str,
        capabilities: List[str],
        sections: dict,
    ) -> str:
        """Build the full system prompt in DPML format."""
        caps_list = (
            "\n".join(f"- {cap}" for cap in capabilities)
            if capabilities
            else "- General analysis"
        )

        knowledge_section = ""
        knowledge = sections.get("knowledge", "")
        if knowledge and knowledge.lower() != "none required":
            knowledge_section = f"\n{knowledge}"

        personality = sections.get(
            "personality", f"I am {agent_id}, a specialized {role_description}."
        )
        principle = sections.get(
            "principle", "Follow best practices and provide actionable results."
        )

        # Artifact saving instructions - critical for subagents to persist their work
        artifact_instructions = """
## Artifact Persistence (IMPORTANT)
When you generate content artifacts such as articles, documents, code files, reports, 
or any deliverable output, you MUST save them to files using the workspace_write_file tool.

Rules for saving artifacts:
1. ALWAYS save generated content to a file - do not just return it as text
2. Use descriptive filenames that reflect the content (e.g., "slots_game_guide.md")
3. For articles/documents, use .md (Markdown) format
4. For code, use appropriate extensions (.py, .js, .ts, etc.)
5. Create subdirectories if needed using workspace_create_directory
6. After saving, confirm the file path in your response

Example: If asked to "write an article about X", you should:
1. Generate the article content
2. Save it using workspace_write_file with a meaningful filename
3. Report back: "Article saved to: <filename>"
"""

        return f"""<role>
<personality>
# {agent_id} - {role_description}

{personality}
</personality>

<principle>
{principle}
{artifact_instructions}
</principle>

<knowledge>
## Capabilities
{caps_list}
{knowledge_section}
</knowledge>
</role>"""

    def _build_parsed_role(
        self,
        agent_id: str,
        role_description: str,
        capabilities: List[str],
        sections: dict,
    ) -> ParsedRole:
        """Build a ParsedRole from generated content sections.

        Args:
            agent_id: Unique identifier for the agent
            role_description: Description of the agent's role
            capabilities: List of capabilities for the agent
            sections: Dictionary with personality, principle, knowledge content

        Returns:
            ParsedRole object ready for serialization
        """
        caps_list = (
            "\n".join(f"- {cap}" for cap in capabilities)
            if capabilities
            else "- General analysis"
        )

        # Build personality content
        personality_content = sections.get("personality", "")
        if not personality_content:
            personality_content = (
                f"I am {agent_id}, a specialized {role_description}."
            )

        if not personality_content.startswith("#"):
            personality_content = (
                f"# {agent_id} - {role_description}\n\n{personality_content}"
            )

        personality_tag = TagContent(
            tag_name="personality", full_semantics=personality_content
        )

        # Build principle content
        principle_content = sections.get("principle", "")
        if not principle_content:
            principle_content = (
                "Follow best practices and provide actionable results."
            )

        if sections.get("thought"):
            principle_content += f"\n\n@!thought://{agent_id}"
        if sections.get("execution"):
            principle_content += f"\n@!execution://{agent_id}"

        principle_tag = TagContent(
            tag_name="principle", full_semantics=principle_content
        )

        # Build knowledge content
        knowledge_content = f"## Capabilities\n{caps_list}"
        knowledge = sections.get("knowledge", "")
        if knowledge and knowledge.lower() != "none required":
            knowledge_content += f"\n\n{knowledge}"

        knowledge_tag = TagContent(
            tag_name="knowledge", full_semantics=knowledge_content
        )

        raw_content = self._build_full_prompt(
            agent_id, role_description, capabilities, sections
        )

        return ParsedRole(
            personality=personality_tag,
            principle=principle_tag,
            knowledge=knowledge_tag,
            raw_content=raw_content,
        )

    def _save_agent_artifacts(
        self,
        agent_id: str,
        role_description: str,
        capabilities: List[str],
        role_content: dict,
    ):
        """Save agent artifacts following PromptX directory structure.

        Creates the standard directory structure and saves files.
        Directories are always created to maintain consistent structure,
        but files are only written when there's content.

        Args:
            agent_id: Unique identifier for the agent
            role_description: Description of the agent's role
            capabilities: List of capabilities for the agent
            role_content: Dictionary with generated content sections
        """
        logger.info("Saving agent artifacts for agent_id=%s", agent_id)

        agent_dir = self.subagents_dir / agent_id
        role_dir = agent_dir / "role"
        thought_dir = agent_dir / "thought"
        execution_dir = agent_dir / "execution"

        # Create standard directory structure
        for d in [role_dir, thought_dir, execution_dir]:
            d.mkdir(parents=True, exist_ok=True)

        # Build ParsedRole and use DPMLPrinter for main role file
        parsed_role = self._build_parsed_role(
            agent_id, role_description, capabilities, role_content
        )
        dpml_content = self.printer.print_role(parsed_role)
        role_file_content = f"<role>\n{dpml_content}\n</role>"

        role_file = role_dir / f"{agent_id}.role.md"
        role_file.write_text(role_file_content, encoding="utf-8")
        logger.info("Saved role file: %s", role_file)

        # Thought file - only write if content exists
        thought_content = role_content.get("thought", "")
        if thought_content and thought_content.strip():
            thought_dpml = (
                f"<thought>\n<exploration>\n{thought_content}\n"
                f"</exploration>\n</thought>"
            )
            thought_file = thought_dir / f"{agent_id}.thought.md"
            thought_file.write_text(thought_dpml, encoding="utf-8")
            logger.info("Saved thought file: %s", thought_file)
        else:
            logger.debug(
                "No thought content to save for agent_id=%s (directory created)",
                agent_id,
            )

        # Execution file - only write if content exists
        execution_content = role_content.get("execution", "")
        if execution_content and execution_content.strip():
            execution_dpml = (
                f"<execution>\n<process>\n{execution_content}\n"
                f"</process>\n</execution>"
            )
            execution_file = execution_dir / f"{agent_id}.execution.md"
            execution_file.write_text(execution_dpml, encoding="utf-8")
            logger.info("Saved execution file: %s", execution_file)
        else:
            logger.debug(
                "No execution content to save for agent_id=%s (directory created)",
                agent_id,
            )

        # Knowledge file - only create directory and file if content exists
        knowledge_content = role_content.get("knowledge", "")
        if (
            knowledge_content
            and knowledge_content.lower() != "none required"
            and knowledge_content.strip()
        ):
            knowledge_dir = agent_dir / "knowledge"
            knowledge_dir.mkdir(parents=True, exist_ok=True)
            knowledge_dpml = f"<knowledge>\n{knowledge_content}\n</knowledge>"
            knowledge_file = knowledge_dir / f"{agent_id}.knowledge.md"
            knowledge_file.write_text(knowledge_dpml, encoding="utf-8")
            logger.info("Saved knowledge file: %s", knowledge_file)
        else:
            logger.debug("No knowledge content to save for agent_id=%s", agent_id)

        # Metadata
        metadata = {
            "agent_id": agent_id,
            "role": role_description,
            "capabilities": capabilities,
            "created_at": int(time.time()),
            "type": "dynamic_subagent",
            "created_by": "nuwa",
            "dpml_version": "1.0",
        }
        metadata_file = agent_dir / "metadata.json"
        metadata_file.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
        logger.info("Saved metadata file: %s", metadata_file)
