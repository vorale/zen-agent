"""Claude Skills Integration - Progressive Disclosure Pattern"""

import re
from pathlib import Path
from typing import Optional
import yaml
from strands import tool


class SkillLoader:
    """Load and manage Claude Skills with progressive disclosure"""
    
    def __init__(self, skills_dir: str = "./skills"):
        self.skills_dir = Path(skills_dir)
        self.skills: dict[str, dict] = {}
    
    def discover_skills(self) -> list[dict]:
        """Discover all SKILL.md files"""
        if not self.skills_dir.exists():
            return []
        
        for skill_file in self.skills_dir.rglob("SKILL.md"):
            skill = self._load_skill(skill_file)
            if skill:
                self.skills[skill['name']] = skill
        
        return list(self.skills.values())
    
    def _load_skill(self, skill_path: Path) -> Optional[dict]:
        """Load single skill from SKILL.md"""
        try:
            content = skill_path.read_text(encoding="utf-8")
            
            # Parse YAML frontmatter
            match = re.match(r"^---\n(.*?)\n---\n(.*)$", content, re.DOTALL)
            if not match:
                return None
            
            frontmatter = yaml.safe_load(match.group(1))
            skill_content = match.group(2).strip()
            
            if "name" not in frontmatter or "description" not in frontmatter:
                return None
            
            # Process paths to absolute
            skill_dir = skill_path.parent
            processed_content = self._process_paths(skill_content, skill_dir)
            
            return {
                "name": frontmatter["name"],
                "description": frontmatter["description"],
                "content": processed_content,
                "path": skill_path
            }
        except Exception as e:
            print(f"⚠️  Failed to load skill {skill_path}: {e}")
            return None
    
    def _process_paths(self, content: str, skill_dir: Path) -> str:
        """Convert relative paths to absolute paths"""
        # Pattern 1: scripts/, examples/, templates/
        def replace_dir(match):
            prefix, rel_path = match.groups()
            abs_path = skill_dir / rel_path
            return f"{prefix}{abs_path}" if abs_path.exists() else match.group(0)
        
        content = re.sub(
            r"(python\s+|`)((?:scripts|examples|templates|reference)/[^\s`\)]+)",
            replace_dir,
            content
        )
        
        # Pattern 2: Markdown links
        def replace_link(match):
            prefix, link_text, filepath = match.groups()
            clean_path = filepath[2:] if filepath.startswith("./") else filepath
            abs_path = skill_dir / clean_path
            if abs_path.exists():
                return f"{prefix or ''}[{link_text}](`{abs_path}`)"
            return match.group(0)
        
        content = re.sub(
            r"(?:(Read|See|Check)\s+)?\[([^\]]+)\]\(((?:\./)?[^)]+\.(?:md|txt|json|yaml|py|js))\)",
            replace_link,
            content,
            flags=re.IGNORECASE
        )
        
        return content
    
    def get_metadata_prompt(self) -> str:
        """Generate metadata-only prompt (Level 1 Progressive Disclosure)"""
        if not self.skills:
            return ""
        
        lines = ["## Available Skills\n"]
        lines.append("Load full skill content using get_skill(skill_name) when needed.\n")
        
        for skill in self.skills.values():
            lines.append(f"- `{skill['name']}`: {skill['description']}")
        
        return "\n".join(lines)
    
    def get_skill(self, name: str) -> Optional[str]:
        """Get full skill content (Level 2 Progressive Disclosure)"""
        skill = self.skills.get(name)
        if not skill:
            return None
        
        return f"""# Skill: {skill['name']}

{skill['description']}

---

{skill['content']}
"""


# Global skill loader instance
_skill_loader: Optional[SkillLoader] = None


def initialize_skills(skills_dir: str) -> SkillLoader:
    """Initialize skill loader"""
    global _skill_loader
    _skill_loader = SkillLoader(skills_dir)
    skills = _skill_loader.discover_skills()
    print(f"✅ Discovered {len(skills)} skills")
    return _skill_loader


@tool
def get_skill(skill_name: str) -> str:
    """Get complete content and guidance for a specified skill
    
    Args:
        skill_name: Name of the skill to retrieve
    
    Returns:
        Full skill content with instructions and guidance
    """
    import logging
    logger = logging.getLogger(__name__)
    
    logger.info(f"🔧 Loading skill: {skill_name}")
    
    if not _skill_loader:
        logger.error("❌ Skills not initialized")
        return "Error: Skills not initialized"
    
    content = _skill_loader.get_skill(skill_name)
    if not content:
        available = ", ".join(_skill_loader.skills.keys())
        logger.warning(f"❌ Skill '{skill_name}' not found. Available: {available}")
        return f"Skill '{skill_name}' not found. Available: {available}"
    
    logger.info(f"✅ Skill '{skill_name}' loaded successfully ({len(content)} chars)")
    return content
    
    return content
