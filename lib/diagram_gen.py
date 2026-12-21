"""Diagram generation using AI models.

NOT RUNNABLE: imports lib.image_gen (get_style_guide), which has never been in this repo.
If you repair it, call Gemini through the proxy's /v1/raw: /v1/generate drops thinking_level.

This module generates technical diagrams through either:
1. SVG mode: Generate SVG candidates → render → select best → optionally beautify
2. Direct mode: Generate images directly using Gemini image generation (faster)

Usage:
    from lib.diagram_gen import generate_diagram

    # SVG mode (default)
    result = generate_diagram(
        prompt="Detailed description of the diagram...",
        semantic_name="process-flow",
        provenance_why="Creating diagram for the lipid-lowering proposal",
    )

    # Direct image mode (faster)
    result = generate_diagram(
        prompt="...",
        semantic_name="cardiovascular-pathway",
        provenance_why="...",
        mode="direct",
    )
"""

import logging
import os
import shutil
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import UTC, datetime
from pathlib import Path

import requests
import yaml
from dotenv import load_dotenv

from lib.api_config import get_model_config
from lib.id import generate_id
from lib.image_gen import get_style_guide

# Load environment variables from .env file
load_dotenv()

# Gemini Proxy settings (same as second_opinion.py)
GEMINI_PROXY_URL = os.getenv("GEMINI_PROXY_URL", "https://gemini-proxy.example-user.workers.dev")
GEMINI_PROXY_KEY = os.getenv("GEMINI_PROXY_KEY", "")

REPO_ROOT = Path(__file__).parent.parent
IMAGE_GEN_DIR = REPO_ROOT / "image-gen"

# Ensure output directory exists
IMAGE_GEN_DIR.mkdir(exist_ok=True)


def _setup_logger(output_dir: Path) -> logging.Logger:
    """Set up a logger that writes to both console and a log file in the output directory."""
    logger = logging.getLogger(f"diagram_gen_{output_dir.name}")
    logger.setLevel(logging.DEBUG)

    # Clear existing handlers
    logger.handlers = []

    # File handler - detailed logs
    log_file = output_dir / "generation.log"
    file_handler = logging.FileHandler(log_file)
    file_handler.setLevel(logging.DEBUG)
    file_formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")
    file_handler.setFormatter(file_formatter)
    logger.addHandler(file_handler)

    # Console handler - info and above
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_formatter = logging.Formatter("[%(levelname)s] %(message)s")
    console_handler.setFormatter(console_formatter)
    logger.addHandler(console_handler)

    return logger


# Module-level logger placeholder (set per-generation)
_current_logger: logging.Logger | None = None


def _log(level: str, msg: str) -> None:
    """Log a message if logger is set, otherwise print."""
    if _current_logger:
        getattr(_current_logger, level)(msg)
    else:
        print(f"[{level.upper()}] {msg}")


def _call_gemini_proxy(prompt: str, model: str | None = None) -> str:
    """Call Gemini via proxy for text generation with retry logic."""
    if model is None:
        model_config = get_model_config("fast")
        model = model_config.model

    headers = {"Content-Type": "application/json"}
    if GEMINI_PROXY_KEY:
        headers["X-Proxy-Key"] = GEMINI_PROXY_KEY

    # Retry logic with exponential backoff
    max_retries = 3
    backoff_times = [5, 15, 30]  # seconds
    last_error = None

    for attempt in range(max_retries + 1):
        try:
            response = requests.post(
                f"{GEMINI_PROXY_URL}/v1/generate",
                headers=headers,
                json={"prompt": prompt, "model": model},
                timeout=120,
                verify=False,
            )

            if response.ok:
                break  # Success

            # Retry on 5xx errors
            if response.status_code >= 500 and attempt < max_retries:
                wait_time = backoff_times[attempt]
                _log(
                    "warning",
                    f"Gemini API error {response.status_code}, "
                    f"retrying in {wait_time}s (attempt {attempt + 1}/{max_retries})...",
                )
                time.sleep(wait_time)
                last_error = f"Gemini proxy error: {response.status_code} - {response.text}"
                continue

            raise Exception(f"Gemini proxy error: {response.status_code} - {response.text}")

        except requests.exceptions.RequestException as e:
            if attempt < max_retries:
                wait_time = backoff_times[attempt]
                _log(
                    "warning",
                    f"Request failed: {e}, "
                    f"retrying in {wait_time}s (attempt {attempt + 1}/{max_retries})...",
                )
                time.sleep(wait_time)
                last_error = str(e)
                continue
            raise Exception(f"Gemini request failed after {max_retries} retries: {e}") from e

    if not response.ok:
        raise Exception(last_error or f"Gemini proxy error: {response.status_code}")

    data = response.json()
    if "error" in data:
        raise Exception(f"Gemini API error: {data['error']}")

    return data.get("text", "")


def _render_svg_to_image(svg_content: str, output_path: Path) -> bool:
    """Render SVG to PNG image."""
    try:
        import cairosvg

        cairosvg.svg2png(bytestring=svg_content.encode(), write_to=str(output_path))
        return True
    except ImportError:
        # Fallback: try using svglib + reportlab
        try:
            from io import BytesIO

            from reportlab.graphics import renderPM
            from svglib.svglib import svg2rlg

            drawing = svg2rlg(BytesIO(svg_content.encode()))
            if drawing:
                renderPM.drawToFile(drawing, str(output_path), fmt="PNG")
                return True
        except ImportError:
            pass

        # Last resort: save SVG and note that rendering failed
        svg_path = output_path.with_suffix(".svg")
        svg_path.write_text(svg_content)
        return False
    except Exception as e:
        _log("error", f"SVG rendering failed: {e}")
        return False


def _extract_svg_from_response(text: str) -> str | None:
    """Extract SVG content from model response."""
    import re

    # Try to find SVG in code blocks
    svg_match = re.search(r"```(?:svg|xml)?\s*(.*?)```", text, re.DOTALL)
    if svg_match:
        content = svg_match.group(1).strip()
        if "<svg" in content:
            return content

    # Try to find raw SVG tags
    svg_match = re.search(r"(<svg[^>]*>.*?</svg>)", text, re.DOTALL)
    if svg_match:
        return svg_match.group(1)

    return None


def _generate_single_svg(
    index: int,
    svg_prompt: str,
    output_dir: Path,
) -> dict:
    """Generate a single SVG candidate using proxy."""
    try:
        response_text = _call_gemini_proxy(svg_prompt)
        svg_content = _extract_svg_from_response(response_text)

        candidate = {
            "index": index,
            "svg_path": None,
            "image_path": None,
            "raw_response": response_text[:2000],
            "success": False,
        }

        if svg_content:
            svg_path = output_dir / f"candidate_{index}.svg"
            svg_path.write_text(svg_content)
            candidate["svg_path"] = str(svg_path)

            # Render to image
            image_path = output_dir / f"candidate_{index}.png"
            if _render_svg_to_image(svg_content, image_path):
                candidate["image_path"] = str(image_path)
                candidate["success"] = True

        return candidate
    except Exception as e:
        return {
            "index": index,
            "error": str(e),
            "success": False,
        }


def _generate_svg_candidates_parallel(
    prompt: str,
    style_guide: str,
    n_candidates: int,
    output_dir: Path,
) -> list[dict]:
    """Generate N SVG diagram candidates in parallel using Gemini."""
    svg_prompt = f"""You are a technical diagram generator. Create an SVG diagram based on the following requirements.

## Style Guide
{style_guide}

## Diagram Requirements
{prompt}

## Output Instructions
1. Generate a complete, valid SVG diagram
2. Use the color palette and shapes from the style guide
3. Include clear labels and annotations
4. Use viewBox for scalability (e.g., viewBox="0 0 800 600")
5. Keep the design clean and professional
6. Output ONLY the SVG code wrapped in ```svg ... ``` tags

Generate the SVG now:"""

    candidates = []
    with ThreadPoolExecutor(max_workers=n_candidates) as executor:
        futures = {
            executor.submit(_generate_single_svg, i, svg_prompt, output_dir): i
            for i in range(n_candidates)
        }

        for future in as_completed(futures):
            candidates.append(future.result())

    # Sort by index for consistent ordering
    candidates.sort(key=lambda x: x["index"])
    return candidates


def _generate_single_image_direct(
    index: int,
    prompt: str,
    style_guide: str,
    output_dir: Path,
) -> dict:
    """Generate a single image directly using Gemini image generation via proxy."""
    import base64

    image_prompt = f"""Create a professional technical diagram based on these requirements:

## Style Guide
{style_guide}

## Diagram Requirements
{prompt}

Generate a clean, professional technical diagram with:
- Clear labels and annotations
- Professional color scheme
- Crisp lines and shapes
- Readable text
- Good visual hierarchy"""

    try:
        image_gen_config = get_model_config("image_generation")

        headers = {"Content-Type": "application/json"}
        if GEMINI_PROXY_KEY:
            headers["X-Proxy-Key"] = GEMINI_PROXY_KEY

        candidate = {
            "index": index,
            "image_path": None,
            "success": False,
        }

        # Retry logic with exponential backoff
        max_retries = 2
        backoff_times = [2, 4]
        last_error = None

        for attempt in range(max_retries + 1):
            try:
                response = requests.post(
                    f"{GEMINI_PROXY_URL}/v1/generate-image",
                    headers=headers,
                    json={"prompt": image_prompt, "model": image_gen_config.model},
                    timeout=180,
                    verify=False,
                )

                if response.ok:
                    break

                # Retry on 5xx errors
                if response.status_code >= 500 and attempt < max_retries:
                    wait_time = backoff_times[attempt]
                    _log(
                        "warning", f"Image gen {response.status_code}, retrying in {wait_time}s..."
                    )
                    time.sleep(wait_time)
                    last_error = f"Proxy error: {response.status_code} - {response.text[:200]}"
                    continue

                candidate["error"] = f"Proxy error: {response.status_code} - {response.text[:500]}"
                return candidate

            except requests.exceptions.RequestException as e:
                last_error = str(e)
                if attempt < max_retries:
                    wait_time = backoff_times[attempt]
                    _log("warning", f"Request error, retrying in {wait_time}s: {e}")
                    time.sleep(wait_time)
                    continue
                candidate["error"] = f"Request failed: {e}"
                return candidate

        if not response.ok:
            candidate["error"] = last_error or f"Proxy error: {response.status_code}"
            return candidate

        data = response.json()

        if "error" in data:
            candidate["error"] = f"Gemini API error: {data['error']}"
            return candidate

        # Extract images from response
        images = data.get("images", [])
        if images:
            image_data = base64.b64decode(images[0]["data"])
            image_path = output_dir / f"candidate_{index}.png"
            image_path.write_bytes(image_data)
            candidate["image_path"] = str(image_path)
            candidate["success"] = True

        return candidate
    except Exception as e:
        return {
            "index": index,
            "error": str(e),
            "success": False,
        }


def _generate_images_direct_parallel(
    prompt: str,
    style_guide: str,
    n_candidates: int,
    output_dir: Path,
) -> list[dict]:
    """Generate N image candidates directly in parallel via proxy."""
    candidates = []
    with ThreadPoolExecutor(max_workers=n_candidates) as executor:
        futures = {
            executor.submit(_generate_single_image_direct, i, prompt, style_guide, output_dir): i
            for i in range(n_candidates)
        }

        for future in as_completed(futures):
            candidates.append(future.result())

    candidates.sort(key=lambda x: x["index"])
    return candidates


def _select_best_candidate(
    candidates: list[dict],
    original_prompt: str,
) -> int | None:
    """Select the best candidate from generated diagrams using multimodal comparison.

    Uses Gemini's /v1/raw endpoint to compare candidate images and select the best one
    based on clarity, accuracy, and adherence to the original prompt.
    """
    import base64

    # Filter to successful candidates with images
    valid_candidates = [c for c in candidates if c.get("success") and c.get("image_path")]
    if not valid_candidates:
        return None

    # If only one candidate, return it
    if len(valid_candidates) == 1:
        return valid_candidates[0]["index"]

    # Build multimodal prompt for comparison
    prompt_parts = []

    prompt_text = f"""You are evaluating technical diagram candidates. Compare the following {len(valid_candidates)} images and select the BEST one.

## Original Requirements
{original_prompt}

## Evaluation Criteria
1. **Clarity**: Are labels readable? Are lines crisp?
2. **Accuracy**: Does it match the requirements?
3. **Completeness**: Are all requested elements present?
4. **Visual Quality**: Professional appearance, good layout

## Your Task
Review each image and respond with ONLY the number of the best candidate (1, 2, 3, etc.).
If all are poor quality, still pick the best one.

"""
    prompt_parts.append({"text": prompt_text})

    # Add each candidate image
    for i, candidate in enumerate(valid_candidates):
        image_path = Path(candidate["image_path"])
        if not image_path.exists():
            continue

        try:
            with open(image_path, "rb") as f:
                img_data = base64.b64encode(f.read()).decode("utf-8")

            # Determine mime type
            suffix = image_path.suffix.lower()
            mime_type = {
                ".png": "image/png",
                ".jpg": "image/jpeg",
                ".jpeg": "image/jpeg",
                ".gif": "image/gif",
                ".webp": "image/webp",
            }.get(suffix, "image/png")

            prompt_parts.append({"text": f"\n--- Candidate {i + 1} ---\n"})
            prompt_parts.append(
                {
                    "inline_data": {
                        "mime_type": mime_type,
                        "data": img_data,
                    }
                }
            )
        except Exception as e:
            _log("warning", f"Could not encode candidate {i}: {e}")
            continue

    prompt_parts.append(
        {"text": "\n\nWhich candidate number is the best? Reply with just the number:"}
    )

    # Call Gemini via /v1/raw for multimodal comparison
    headers = {"Content-Type": "application/json"}
    if GEMINI_PROXY_KEY:
        headers["X-Proxy-Key"] = GEMINI_PROXY_KEY

    try:
        model_config = get_model_config("critic")

        gemini_body = {
            "model": model_config.model,
            "contents": [{"parts": prompt_parts}],
        }

        # Retry logic
        max_retries = 2
        response = None

        for attempt in range(max_retries + 1):
            try:
                response = requests.post(
                    f"{GEMINI_PROXY_URL}/v1/raw",
                    headers=headers,
                    json=gemini_body,
                    timeout=120,
                    verify=False,
                )
                if response.ok:
                    break
                if response.status_code >= 500 and attempt < max_retries:
                    time.sleep(2 ** (attempt + 1))
                    continue
            except requests.exceptions.RequestException:
                if attempt < max_retries:
                    time.sleep(2 ** (attempt + 1))
                    continue
                break

        if response and response.ok:
            data = response.json()
            # Extract response text
            response_text = ""
            candidates_data = data.get("candidates", [])
            if candidates_data:
                parts = candidates_data[0].get("content", {}).get("parts", [])
                for part in parts:
                    if "text" in part:
                        response_text += part["text"]

            # Parse the selection (look for a number)
            import re

            match = re.search(r"\b([1-9])\b", response_text.strip())
            if match:
                selected_num = int(match.group(1))
                if 1 <= selected_num <= len(valid_candidates):
                    _log("info", f"Gemini selected candidate {selected_num}")
                    _log("debug", f"Selection response: {response_text.strip()}")
                    return valid_candidates[selected_num - 1]["index"]

        _log("warning", f"Could not parse selection from response: {response_text[:100]}")

    except Exception as e:
        _log("warning", f"Multimodal selection failed: {e}")

    # Fallback: return first valid candidate
    _log("info", "Falling back to first valid candidate")
    return valid_candidates[0]["index"]


def generate_diagram(
    prompt: str,
    semantic_name: str,
    provenance_why: str,
    n_candidates: int = 3,
    conversation_id: str | None = None,
    mode: str = "svg",
) -> dict:
    """
    Generate a diagram using AI.

    Args:
        prompt: Detailed description of the desired diagram
        semantic_name: Short semantic name for the output folder
        provenance_why: Why this diagram is being created
        n_candidates: Number of candidates to generate (default: 3)
        conversation_id: Optional session ID for provenance
        mode: "svg" for SVG generation, "direct" for direct image generation

    Returns:
        Dict with paths to all generated artifacts and metadata
    """
    global _current_logger

    # Generate ID and create output directory
    diagram_id = generate_id()
    folder_name = f"{diagram_id}-{semantic_name}"
    output_dir = IMAGE_GEN_DIR / folder_name
    output_dir.mkdir(parents=True, exist_ok=True)

    # Set up logging for this generation
    _current_logger = _setup_logger(output_dir)
    _log("info", f"=== Starting diagram generation: {semantic_name} ===")
    _log("info", f"ID: {diagram_id}")
    _log("info", f"Mode: {mode}")
    _log("info", f"Candidates: {n_candidates}")
    _log("debug", f"Output directory: {output_dir}")
    _log("debug", f"Prompt: {prompt[:200]}...")

    # Create subdirectory for candidates
    candidates_dir = output_dir / "candidates"
    candidates_dir.mkdir(exist_ok=True)

    # Save the original prompt
    (output_dir / "prompt.txt").write_text(prompt)

    # Load style guide
    style_guide = get_style_guide()
    _log("debug", "Loaded style guide")

    # Initialize result
    result = {
        "id": diagram_id,
        "folder": str(output_dir),
        "prompt": prompt,
        "semantic_name": semantic_name,
        "mode": mode,
        "candidates": [],
        "selected_index": None,
        "final_image": None,
        "success": False,
        "error": None,
    }

    try:
        _log("info", f"Generating {n_candidates} candidates ({mode} mode)...")

        if mode == "direct":
            # Direct image generation mode via proxy
            candidates = _generate_images_direct_parallel(
                prompt, style_guide, n_candidates, candidates_dir
            )
        else:
            # SVG mode (default)
            candidates = _generate_svg_candidates_parallel(
                prompt, style_guide, n_candidates, candidates_dir
            )

        result["candidates"] = candidates

        # Log candidate results
        successful = [c for c in candidates if c.get("success")]
        failed = [c for c in candidates if not c.get("success")]
        _log("info", f"Generated {len(successful)} successful, {len(failed)} failed candidates")
        for c in candidates:
            if c.get("success"):
                _log("debug", f"  Candidate {c['index']}: SUCCESS - {c.get('image_path')}")
            else:
                _log(
                    "warning",
                    f"  Candidate {c['index']}: FAILED - {c.get('error', 'unknown error')}",
                )

        # Select best candidate
        _log("info", "Selecting best candidate...")
        selected_idx = _select_best_candidate(candidates, prompt)
        result["selected_index"] = selected_idx

        if selected_idx is None:
            _log("error", "No valid candidates generated")
            result["error"] = "No valid candidates generated"
            return result

        _log("info", f"Selected candidate index: {selected_idx}")
        selected_candidate = next(c for c in candidates if c["index"] == selected_idx)

        # Copy selected to output
        if selected_candidate.get("image_path"):
            final_image = output_dir / "final.png"
            shutil.copy(selected_candidate["image_path"], final_image)
            result["final_image"] = str(final_image)
            result["success"] = True
            _log("info", f"Final image saved: {final_image}")

        if mode == "svg" and selected_candidate.get("svg_path"):
            final_svg = output_dir / "final.svg"
            shutil.copy(selected_candidate["svg_path"], final_svg)
            _log("info", f"Final SVG saved: {final_svg}")

        _log("info", "=== Generation completed successfully ===")

    except Exception as e:
        result["error"] = str(e)
        import traceback

        error_trace = traceback.format_exc()
        _log("error", f"Generation failed: {e}")
        _log("error", f"Traceback:\n{error_trace}")

    # Create metadata file
    meta = {
        "id": diagram_id,
        "created_at": datetime.now(UTC).isoformat(),
        "semantic_name": semantic_name,
        "mode": mode,
        "provenance": {
            "conversation_id": conversation_id or "unknown",
            "context_summary": f"Diagram generation: {semantic_name}",
        },
        "provenance_why": provenance_why,
        "prompt_preview": prompt[:500] + "..." if len(prompt) > 500 else prompt,
        "n_candidates": n_candidates,
        "selected_index": result["selected_index"],
        "success": result["success"],
        "error": result["error"],
    }

    with open(output_dir / "meta.yaml", "w") as f:
        yaml.dump(meta, f, default_flow_style=False, sort_keys=False)

    return result
