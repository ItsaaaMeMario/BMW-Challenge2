import os
import json
import google.generativeai as genai

# 1. Get the API key from a global environment variable
# This is the standard practice for handling "global" API keys.
API_KEY = os.environ.get("GOOGLE_API_KEY")

if not API_KEY:
    raise ValueError("GOOGLE_API_KEY environment variable not set. "
                     "Please set it before running the script.")

# 2. Configure the Gemini API
genai.configure(api_key=API_KEY)


# TODO EXCEPTION HANDLING
def extract_skills_from_description(file_path: str) -> dict:
    """
    Reads a project description from a .txt file and uses the 
    Gemini API to extract relevant job skills and educational backgrounds.
    
    Args:
        file_path: The full path to the .txt file.

    Returns:
        A dict containing the parsed JSON response with keys "skills" and "education".
        On error, returns a dict with empty lists and an "error" field describing the problem.
    """
    
    # 3. Read the text file
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            project_text = f.read()
    except FileNotFoundError:
        return {"skills": [], "education": [], "error": f"File not found: {file_path}"}
    except Exception as e:
        return {"skills": [], "education": [], "error": f"Error reading file: {e}"}

    # 4. Set up the model
    # Using 'gemini-1.5-flash' for speed and efficiency in extraction tasks
    model = genai.GenerativeModel('gemini-2.5-pro')

    # 5. Craft a clear prompt for the API that requests JSON output
    prompt = f"""
    You are an expert HR analyst and recruiter specializing in talent matching for technical projects. Your task is to analyze a given project description and infer a single, cohesive job profile for one specific role that would best execute the project. Do not mix roles (e.g., avoid combining engineer skills with HR competencies—focus on one unified profile, such as a Software Engineer or Data Analyst).
    Based on the project description, extract and synthesize:
    Exactly 3 concrete technical skills (e.g., Python, SQL, React) that are directly relevant and essential for the role.
    Exactly 2 relevant educational backgrounds or fields of study (e.g., Computer Science, Data Engineering) that align with the skills and project needs.
    Output only a valid JSON object in this exact structure. Each array item must represent precisely one skill or field (no duplicates, no sub-lists). If fewer than the required items are identifiable, pad with empty strings or use empty arrays where appropriate—but aim for the specified counts. No additional text, explanations, or markdown.
    
    {{
        "skills": ["skill1", "skill2", ...],  // Array of all technical skills, soft skills, and methodologies
        "education": ["field1", "field2", ...] // Array of relevant fields of study or degrees
    }}
    
    Extract all relevant:
    - Ten Concrete Technical skills (e.g., Python, SQL, React)
    - Two Educational backgrounds and fields of study
    
    Important: Return ONLY the JSON object, no additional text or explanation.
    If no items found for a category, return an empty array [].

    Project Description to analyze:
    {project_text}
    """

    # 6. Make the API call and ensure JSON response
    try:
        response = model.generate_content(prompt)

        # If the response is empty or there's an error
        if not response or not getattr(response, "text", None):
            return {"skills": [], "education": []}

        text = response.text.strip()

        # Try to parse the text as JSON directly
        try:
            parsed = json.loads(text)
            return parsed
        except json.JSONDecodeError:
            # Try to extract a JSON object from the text (in case the model added stray text)
            start = text.find('{')
            end = text.rfind('}')
            if start != -1 and end != -1 and end > start:
                candidate = text[start:end+1]
                try:
                    parsed = json.loads(candidate)
                    return parsed
                except json.JSONDecodeError as e:
                    return {"skills": [], "education": [], "error": f"JSON decode failed: {e}"}
            else:
                return {"skills": [], "education": [], "error": "No JSON object found in model response."}
    except Exception as e:
        # Return valid dict even in case of error
        return {"skills": [], "education": [], "error": str(e)}


# --- How to use the function ---
if __name__ == "__main__":
    
    # Define the path to the text file
    file_to_analyze = "outputs/full_text.txt"
    
    # Run the extraction
    analysis_result = extract_skills_from_description(file_to_analyze)
    
    # Print the result (pretty JSON if dict)
    print(analysis_result)
    print("--- Gemini Analysis Result ---")
    if isinstance(analysis_result, dict):
        print(json.dumps(analysis_result, indent=2, ensure_ascii=False))
    else:
        print(analysis_result)
    print("------------------------------")
