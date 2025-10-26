import os
import json
from openai import OpenAI
from dotenv import load_dotenv
from pathlib import Path

# Load environment variables


def extract_skills_from_description(file_path: str) -> dict:
    """
    Reads a project description from a .txt file and uses the OpenAI API
    to extract relevant job skills and educational backgrounds.

    Args:
        file_path: The full path to the .txt file.

    Returns:
        A dict containing the parsed JSON response with keys "skills" and "education".
        On error, returns a dict with empty lists and an "error" field describing the problem.
    """
    env_path = Path(__file__).resolve().parent.parent / '.env'
    load_dotenv(env_path)
    api_key = os.getenv("OPENAI_API_KEY")
    client = OpenAI(api_key=api_key) if api_key else None

    # If no client provided, return safe empty result
    if client is None:
        return {"skills": [], "education": [], "error": "No OpenAI client provided"}

    # 3. Read the text file
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            project_text = f.read()
    except FileNotFoundError:
        return {"skills": [], "education": [], "error": f"File not found: {file_path}"}
    except Exception as e:
        return {"skills": [], "education": [], "error": f"Error reading file: {e}"}

    # 4. Craft a clear prompt for the API that requests JSON output
    prompt = f"""
    You are an expert HR analyst and recruiter specializing in talent matching for technical projects.
    Analyze the following project description and infer a single, unified job profile (e.g., Data Scientist, Frontend Developer, etc.).
    Focus on one role only.

    Based on the description, extract:
    - Exactly 10 concrete technical skills (e.g., Python, SQL, React)
    - Exactly 2 relevant educational backgrounds or fields of study (e.g., Computer Science, Data Engineering)

    Output only valid JSON in the following structure:

    {{
        "skills": ["skill1", "skill2", ...],
        "education": ["field1", "field2", ...]
    }}

    Do not include any explanations, comments, or markdown. 
    If fewer than the specified number of items can be identified, use empty strings to pad the arrays.

    Project Description:
    {project_text}
    """

    # 5. Make the API call
    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",  # You can use "gpt-4o" or "gpt-4.1" for higher accuracy
            messages=[
                {"role": "system", "content": "You are a helpful assistant that outputs only valid JSON."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.2
        )

        text = response.choices[0].message.content.strip()

        # 6. Try to parse the JSON output
        try:
            parsed = json.loads(text)
            return parsed
        except json.JSONDecodeError:
            # Try to recover JSON if model added extra text
            start = text.find('{')
            end = text.rfind('}')
            if start != -1 and end != -1 and end > start:
                candidate = text[start:end + 1]
                try:
                    parsed = json.loads(candidate)
                    return parsed
                except json.JSONDecodeError as e:
                    return {"skills": [], "education": [], "error": f"JSON decode failed: {e}"}
            else:
                return {"skills": [], "education": [], "error": "No JSON object found in model response."}

    except Exception as e:
        return {"skills": [], "education": [], "error": str(e)}


# --- How to use the function ---
if __name__ == "__main__":
    file_to_analyze = "outputs/full_text.txt"

    analysis_result = extract_skills_from_description(file_to_analyze)

    print("--- OpenAI Analysis Result ---")
    if isinstance(analysis_result, dict):
        print(json.dumps(analysis_result, indent=2, ensure_ascii=False))
    else:
        print(analysis_result)
    print("------------------------------")
