"""Fuzzy string matching utilities for file editing"""

from typing import Optional


def levenshtein_distance(a: str, b: str) -> int:
    """
    Calculate Levenshtein (edit) distance between two strings.
    
    Returns the minimum number of single-character edits (insertions,
    deletions, or substitutions) required to change one string into the other.
    """
    if not a:
        return len(b)
    if not b:
        return len(a)
    
    # Create matrix
    matrix = [[0] * (len(b) + 1) for _ in range(len(a) + 1)]
    
    # Initialize first row and column
    for i in range(len(a) + 1):
        matrix[i][0] = i
    for j in range(len(b) + 1):
        matrix[0][j] = j
    
    # Fill matrix
    for i in range(1, len(a) + 1):
        for j in range(1, len(b) + 1):
            cost = 0 if a[i-1] == b[j-1] else 1
            matrix[i][j] = min(
                matrix[i-1][j] + 1,      # deletion
                matrix[i][j-1] + 1,      # insertion
                matrix[i-1][j-1] + cost  # substitution
            )
    
    return matrix[len(a)][len(b)]


def simple_replace(content: str, old: str, new: str, replace_all: bool = False) -> Optional[str]:
    """
    Strategy 1: Simple exact string match.
    Fastest and most direct approach.
    """
    if old not in content:
        return None
    
    if replace_all:
        return content.replace(old, new)
    else:
        return content.replace(old, new, 1)


def line_trimmed_replace(content: str, old: str, new: str, replace_all: bool = False) -> Optional[str]:
    """
    Strategy 2: Match with trimmed whitespace per line.
    Handles leading/trailing spaces and indentation variations.
    """
    old_lines = [line.strip() for line in old.split('\n')]
    content_lines = content.split('\n')
    
    matches = []
    
    # Find all matching blocks
    for i in range(len(content_lines) - len(old_lines) + 1):
        block = content_lines[i:i + len(old_lines)]
        block_trimmed = [line.strip() for line in block]
        
        if block_trimmed == old_lines:
            # Found match - store original block with whitespace
            original_block = '\n'.join(content_lines[i:i + len(old_lines)])
            matches.append((i, original_block))
    
    if not matches:
        return None
    
    # Replace matches
    result = content
    if replace_all:
        for _, original_block in matches:
            result = result.replace(original_block, new, 1)
    else:
        # Replace only first match
        _, original_block = matches[0]
        result = result.replace(original_block, new, 1)
    
    return result


def block_anchor_replace(content: str, old: str, new: str, replace_all: bool = False) -> Optional[str]:
    """
    Strategy 3: Use first and last lines as anchors.
    Calculate similarity for middle lines using Levenshtein distance.
    Most sophisticated strategy for complex blocks.
    """
    old_lines = old.split('\n')
    
    # Need at least 3 lines for meaningful anchors
    if len(old_lines) < 3:
        return None
    
    first_line = old_lines[0].strip()
    last_line = old_lines[-1].strip()
    content_lines = content.split('\n')
    
    # Find candidates with matching first/last lines
    candidates = []
    for i in range(len(content_lines)):
        if content_lines[i].strip() != first_line:
            continue
        
        for j in range(i + 2, len(content_lines)):
            if content_lines[j].strip() == last_line:
                candidates.append((i, j))
                break
    
    if not candidates:
        return None
    
    # Calculate similarity for each candidate
    scored_candidates = []
    for start, end in candidates:
        block_lines = content_lines[start:end + 1]
        
        # Calculate average Levenshtein distance for middle lines
        if len(block_lines) != len(old_lines):
            continue
        
        total_distance = 0
        middle_lines = len(old_lines) - 2  # Exclude first and last
        
        if middle_lines > 0:
            for k in range(1, len(old_lines) - 1):
                old_line = old_lines[k].strip()
                block_line = block_lines[k].strip()
                distance = levenshtein_distance(old_line, block_line)
                total_distance += distance
            
            avg_distance = total_distance / middle_lines
        else:
            avg_distance = 0
        
        scored_candidates.append((avg_distance, start, end))
    
    if not scored_candidates:
        return None
    
    # Sort by similarity (lower distance = better match)
    scored_candidates.sort(key=lambda x: x[0])
    
    # Replace best match(es)
    result = content
    if replace_all:
        for _, start, end in scored_candidates:
            original_block = '\n'.join(content_lines[start:end + 1])
            result = result.replace(original_block, new, 1)
    else:
        # Replace only best match
        _, start, end = scored_candidates[0]
        original_block = '\n'.join(content_lines[start:end + 1])
        result = result.replace(original_block, new, 1)
    
    return result


def try_all_strategies(content: str, old: str, new: str, replace_all: bool = False) -> tuple[Optional[str], Optional[str]]:
    """
    Try all replacement strategies in order of sophistication.
    
    Returns:
        (new_content, strategy_name) or (None, None) if no match found
    """
    strategies = [
        ("exact match", simple_replace),
        ("line-trimmed match", line_trimmed_replace),
        ("block anchor match", block_anchor_replace),
    ]
    
    for name, strategy in strategies:
        result = strategy(content, old, new, replace_all)
        if result is not None:
            return result, name
    
    return None, None
