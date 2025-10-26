"""
Generate commit message patterns for skill detection using OpenAI.
"""
from typing import Dict, List
import json
import os
import re
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables
env_path = Path(__file__).resolve().parent.parent / '.env'
load_dotenv(env_path)

def generate_skill_patterns(skills: List[str], client=None) -> Dict[str, str]:
    """
    Generate regex patterns for detecting skills in commit messages using OpenAI.
    
    Args:
        skills: List of skill keywords to generate patterns for
        client: Optional OpenAI client instance
    
    Returns:
        Dict mapping skills to their regex patterns
    """
    # If no client and no API key is configured, fall back to simple regex
    # generation based on the skill tokens. This allows offline usage and
    # predictable behavior when OpenAI isn't available.
    if not client:
        api_key = os.getenv('OPENAI_API_KEY')
        if not api_key:
            # Create simple word-based regex patterns as a fallback.
            patterns = {}
            for skill in skills:
                # Normalize skill into a regex that matches common separators
                # e.g. 'react native' -> r"\breact[\s_-]*native\b"
                token = re.sub(r"\s+", r"[\\s_-]*", skill.strip().lower())
                patterns[skill] = rf"\b{token}\b"
            return patterns
        try:
            # Import OpenAI lazily to avoid import-time failures when the
            # openai package isn't installed (enables offline testing).
            from openai import OpenAI as _OpenAI
        except Exception as e:
            raise ImportError("openai package is required for pattern generation") from e
        client = _OpenAI(api_key=api_key)
    
    # Function calling schema for OpenAI
    schema = {
        "name": "generate_skill_patterns",
        "description": "Generate regex patterns to detect technical skills in git commit messages",
        "parameters": {
            "type": "object",
            "properties": {
                "patterns": {
                    "type": "object",
                    "description": "Mapping of skills to their regex patterns",
                    "patternProperties": {
                        ".*": {
                            "type": "object",
                            "properties": {
                                "pattern": {
                                    "type": "string",
                                    "description": "Regex pattern to match skill-related terms in commit messages"
                                },
                                "examples": {
                                    "type": "array",
                                    "items": {"type": "string"},
                                    "description": "Example commit messages that should match this pattern"
                                }
                            },
                            "required": ["pattern", "examples"]
                        }
                    }
                }
            },
            "required": ["patterns"]
        }
    }
    
    prompt = f"""As an expert in technical skill detection and Git commit analysis, create regex patterns 
    to identify the following skills in commit messages: {', '.join(skills)}

    For each skill:
    1. Consider common tools, frameworks, and terminology
    2. Include file extensions and common patterns
    3. Account for variations in spelling/formatting
    4. Add boundaries where appropriate
    5. Make patterns case-insensitive
    
    Return patterns that would match commit messages like:
    - "Update tensorflow model training pipeline"
    - "Fix React component rendering issues"
    - "Add new AWS Lambda functions for processing"
    - "Refactor PostgreSQL queries for better performance"
    
    Include at least 3 example commit messages for each pattern that should match.
    
    Important: Make patterns specific enough to avoid false positives but broad enough to catch variations.
    """
    
    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "You are a skilled regex pattern generator for technical skill detection."},
                {"role": "user", "content": prompt}
            ],
            functions=[schema],
            function_call={"name": "generate_skill_patterns"}
        )
        
        if not response.choices:
            return {}
            
        # Extract function call arguments
        func_args = json.loads(response.choices[0].message.function_call.arguments)
        patterns = func_args.get('patterns', {})
        
        # Convert to simple skill -> pattern mapping
        return {
            skill: data['pattern']
            for skill, data in patterns.items()
            if skill in skills  # Only keep patterns for requested skills
        }
        
    except Exception as e:
        print(f"Error generating patterns: {e}")
        # Fall back to simple escaped patterns
        patterns = {}
        for skill in skills:
            token = re.sub(r"\s+", r"[\\s_-]*", skill.strip().lower())
            patterns[skill] = rf"\b{token}\b"
        return patterns

def update_skill_patterns(skills: List[str]) -> Dict[str, str]:
    """
    Update the SKILL_PATTERNS dictionary with AI-generated patterns.
    
    Args:
        skills: List of skills to generate patterns for
    
    Returns:
        Updated patterns dictionary
    """
    try:
        try:
            from openai import OpenAI as _OpenAI
        except Exception:
            print("openai package not installed; cannot update patterns")
            return {}
        client = _OpenAI(api_key=os.getenv('OPENAI_API_KEY'))
        new_patterns = generate_skill_patterns(skills, client)
        
        if new_patterns:
            # Merge with existing patterns, preferring new ones
            from commit_skills import SKILL_PATTERNS
            updated = SKILL_PATTERNS.copy()
            updated.update(new_patterns)
            return updated
            
    except Exception as e:
        print(f"Error updating patterns: {e}")
    
    return {}

if __name__ == "__main__":
    # Example usage
    example_skills = [
        "Python",
        "Machine Learning",
        "Cloud Computing",
        "DevOps"
    ]
    
    patterns = update_skill_patterns(example_skills)
    
    print("\nGenerated Patterns:")
    print("-" * 40)
    for skill, pattern in patterns.items():
        print(f"\n{skill}:")
        print(f"Pattern: {pattern}")