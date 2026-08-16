"""Image and file download/review using Gemini for deep research.

This module provides functionality to download, review, and select relevant images
for inclusion in deep research reports using Gemini's multimodal capabilities.

Usage:
    from lib.image_review import download_image, download_pdf, download_file, select_best_images

    # Download images during research
    for url in image_urls:
        path = download_image(url, refs_dir, f"img_{i}.png")
        if path:
            downloaded_paths.append(path)

    # Download PDFs (with retry logic for SSL/503 errors)
    pdf_path = download_pdf(pdf_url, refs_dir)

    # Download any file type with custom content-type restrictions
    file_path = download_file(url, refs_dir, allowed_content_types={"application/pdf"})

    # At end of research, review and select best images
    best = select_best_images(
        image_paths=downloaded_paths,
        research_context="Research on magnesium forms and sleep",
        research_query="Which magnesium form is best absorbed?",
        max_images=None,  # None = return all good ones
        min_quality=3,
    )

    # Promote selected images to report
    for result in best:
        print(f"{result['path']}: {result['description']}")
"""

import base64
import os
import re
from pathlib import Path
from urllib.parse import urlparse

import requests
from dotenv import load_dotenv

from lib.api_config import get_model_config

# Load environment variables
REPO_ROOT = Path(__file__).parent.parent
load_dotenv(REPO_ROOT / ".env")

# Gemini Proxy settings
GEMINI_PROXY_URL = os.getenv("GEMINI_PROXY_URL", "https://gemini-proxy.example-user.workers.dev")
GEMINI_PROXY_KEY = os.getenv("GEMINI_PROXY_KEY", "")

# Maximum images per batch (Gemini limit)
MAX_IMAGES_PER_BATCH = 8

# Common image extensions
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".bmp"}

# Common document extensions
DOCUMENT_EXTENSIONS = {".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx"}


def download_image(
    url: str,
    save_dir: str | Path,
    filename: str | None = None,
    timeout: int = 30,
) -> Path | None:
    """
    Download an image from a URL to a local directory.

    Args:
        url: URL of the image to download
        save_dir: Directory to save the image to
        filename: Optional filename (auto-generated from URL if not provided)
        timeout: Request timeout in seconds

    Returns:
        Path to saved image, or None if download failed
    """
    save_dir = Path(save_dir)
    save_dir.mkdir(parents=True, exist_ok=True)

    # Generate filename from URL if not provided
    if filename is None:
        parsed = urlparse(url)
        path_parts = parsed.path.split("/")
        # Find last part that looks like a filename
        for part in reversed(path_parts):
            if "." in part:
                # Clean up the filename
                filename = re.sub(r"[^\w\-.]", "_", part)
                break
        if filename is None:
            # Generate a hash-based name
            import hashlib

            url_hash = hashlib.md5(url.encode()).hexdigest()[:12]
            filename = f"image_{url_hash}.png"

    # Ensure valid extension
    path = Path(filename)
    if path.suffix.lower() not in IMAGE_EXTENSIONS:
        filename = f"{filename}.png"

    save_path = save_dir / filename

    # Skip if already downloaded
    if save_path.exists():
        return save_path

    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (compatible; ResearchBot/1.0)",
            "Accept": "image/*,*/*",
        }
        response = requests.get(url, headers=headers, timeout=timeout, stream=True)
        response.raise_for_status()

        # Check content type
        content_type = response.headers.get("content-type", "")
        if not content_type.startswith("image/"):
            print(f"Warning: {url} is not an image (content-type: {content_type})")
            return None

        # Save the image
        with open(save_path, "wb") as f:
            for chunk in response.iter_content(chunk_size=8192):
                f.write(chunk)

        return save_path

    except requests.RequestException as e:
        print(f"Warning: Failed to download {url}: {e}")
        return None
    except Exception as e:
        print(f"Warning: Error saving {url}: {e}")
        return None


def download_file(
    url: str,
    save_dir: str | Path,
    filename: str | None = None,
    timeout: int = 30,
    allowed_content_types: set[str] | None = None,
    max_retries: int = 2,
) -> Path | None:
    """
    Download a file from a URL to a local directory.

    More flexible than download_image - supports PDFs, documents, and other file types.
    Includes retry logic for transient SSL/TLS failures.

    Args:
        url: URL of the file to download
        save_dir: Directory to save the file to
        filename: Optional filename (auto-generated from URL if not provided)
        timeout: Request timeout in seconds
        allowed_content_types: Set of allowed MIME types (e.g., {"application/pdf", "image/png"}).
                               If None, accepts any content type.
        max_retries: Number of retries for transient failures (SSL, 503, etc.)

    Returns:
        Path to saved file, or None if download failed
    """
    save_dir = Path(save_dir)
    save_dir.mkdir(parents=True, exist_ok=True)

    # Generate filename from URL if not provided
    if filename is None:
        parsed = urlparse(url)
        path_parts = parsed.path.split("/")
        for part in reversed(path_parts):
            if "." in part:
                filename = re.sub(r"[^\w\-.]", "_", part)
                break
        if filename is None:
            import hashlib

            url_hash = hashlib.md5(url.encode()).hexdigest()[:12]
            filename = f"file_{url_hash}"

    save_path = save_dir / filename

    # Skip if already downloaded
    if save_path.exists():
        return save_path

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        ),
        "Accept": "*/*",
        "Accept-Language": "en-US,en;q=0.9",
    }

    last_error = None
    for attempt in range(max_retries + 1):
        try:
            response = requests.get(
                url,
                headers=headers,
                timeout=timeout,
                stream=True,
                verify=True,  # Try with SSL verification first
            )
            response.raise_for_status()

            # Check content type if restrictions specified
            content_type = response.headers.get("content-type", "").split(";")[0].strip()
            if allowed_content_types and content_type not in allowed_content_types:
                print(f"Warning: {url} has unexpected content-type: {content_type}")
                return None

            # Save the file
            with open(save_path, "wb") as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)

            return save_path

        except requests.exceptions.SSLError as e:
            last_error = e
            if attempt < max_retries:
                print(f"SSL error for {url}, retrying without verification...")
                try:
                    # Retry without SSL verification (for sites with cert issues)
                    response = requests.get(
                        url,
                        headers=headers,
                        timeout=timeout,
                        stream=True,
                        verify=False,
                    )
                    response.raise_for_status()

                    content_type = response.headers.get("content-type", "").split(";")[0].strip()
                    if allowed_content_types and content_type not in allowed_content_types:
                        print(f"Warning: {url} has unexpected content-type: {content_type}")
                        return None

                    with open(save_path, "wb") as f:
                        for chunk in response.iter_content(chunk_size=8192):
                            f.write(chunk)

                    return save_path
                except Exception as inner_e:
                    last_error = inner_e
                    continue

        except requests.exceptions.HTTPError as e:
            last_error = e
            status_code = e.response.status_code if e.response else 0
            # Retry on 503 Service Unavailable
            if status_code == 503 and attempt < max_retries:
                import time

                wait_time = 2 ** (attempt + 1)  # Exponential backoff: 2, 4, 8...
                print(f"503 error for {url}, retrying in {wait_time}s...")
                time.sleep(wait_time)
                continue
            print(f"Warning: HTTP error downloading {url}: {e}")
            return None

        except requests.RequestException as e:
            last_error = e
            if attempt < max_retries:
                import time

                wait_time = 2**attempt
                print(f"Request error for {url}, retrying in {wait_time}s...")
                time.sleep(wait_time)
                continue
            print(f"Warning: Failed to download {url}: {e}")
            return None

    print(f"Warning: Failed to download {url} after {max_retries + 1} attempts: {last_error}")
    return None


def download_pdf(
    url: str,
    save_dir: str | Path,
    filename: str | None = None,
    timeout: int = 30,
) -> Path | None:
    """
    Download a PDF from a URL to a local directory.

    Convenience wrapper around download_file for PDF documents.

    Args:
        url: URL of the PDF to download
        save_dir: Directory to save the PDF to
        filename: Optional filename (auto-generated from URL if not provided)
        timeout: Request timeout in seconds

    Returns:
        Path to saved PDF, or None if download failed
    """
    # Generate filename with .pdf extension if not provided
    if filename is None:
        parsed = urlparse(url)
        path_parts = parsed.path.split("/")
        for part in reversed(path_parts):
            if part.lower().endswith(".pdf"):
                filename = re.sub(r"[^\w\-.]", "_", part)
                break
        if filename is None:
            import hashlib

            url_hash = hashlib.md5(url.encode()).hexdigest()[:12]
            filename = f"document_{url_hash}.pdf"

    return download_file(
        url=url,
        save_dir=save_dir,
        filename=filename,
        timeout=timeout,
        allowed_content_types={"application/pdf", "application/x-pdf"},
    )


def download_images_batch(
    urls: list[str],
    save_dir: str | Path,
    prefix: str = "img",
) -> list[Path]:
    """
    Download multiple images, returning list of successfully downloaded paths.

    Args:
        urls: List of image URLs
        save_dir: Directory to save images to
        prefix: Prefix for auto-generated filenames

    Returns:
        List of paths to successfully downloaded images
    """
    downloaded = []
    for i, url in enumerate(urls):
        filename = f"{prefix}_{i:03d}{_get_extension_from_url(url)}"
        path = download_image(url, save_dir, filename)
        if path:
            downloaded.append(path)
    return downloaded


def _get_extension_from_url(url: str) -> str:
    """Extract image extension from URL, defaulting to .png."""
    parsed = urlparse(url)
    path = parsed.path.lower()
    for ext in IMAGE_EXTENSIONS:
        if path.endswith(ext):
            return ext
    return ".png"


def _encode_image(image_path: Path) -> tuple[str, str]:
    """Encode an image to base64 and determine MIME type."""
    suffix = image_path.suffix.lower()
    mime_types = {
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".gif": "image/gif",
        ".webp": "image/webp",
    }
    mime_type = mime_types.get(suffix, "image/png")

    with open(image_path, "rb") as f:
        data = base64.b64encode(f.read()).decode("utf-8")

    return data, mime_type


def review_images_for_relevance(
    image_paths: list[str | Path],
    research_context: str,
    research_query: str,
    model: str | None = None,
) -> list[dict]:
    """
    Review images for relevance to a deep research report.

    Uses Gemini's multimodal capabilities to analyze images and determine
    which are most relevant to include in the final report.

    Args:
        image_paths: List of paths to images to review (max 8 at a time)
        research_context: Background context for the research
        research_query: The specific research question being investigated
        model: Gemini model to use (default: from api_config "vision" or "critic")

    Returns:
        List of dicts with:
        - path: Original image path
        - relevant: bool - whether image should be included
        - description: str - description of what the image shows
        - relevance_reason: str - why it's relevant (or not)
        - quality_score: int 1-5 - how useful/clear the image is

    Raises:
        ValueError: If more than MAX_IMAGES_PER_BATCH images provided
    """
    if len(image_paths) > MAX_IMAGES_PER_BATCH:
        raise ValueError(
            f"Maximum {MAX_IMAGES_PER_BATCH} images per batch. "
            f"Got {len(image_paths)}. Call multiple times for more images."
        )

    if not image_paths:
        return []

    # Get model config
    if model is None:
        try:
            model_config = get_model_config("vision")
            model = model_config.model
        except Exception:
            model_config = get_model_config("critic")
            model = model_config.model

    # Build the prompt with images
    prompt_parts = []

    # Text instruction
    prompt_text = f"""You are reviewing images for inclusion in a deep research report.

## Research Context
{research_context}

## Research Question
{research_query}

## Task
For each of the {len(image_paths)} images provided, analyze:
1. What the image shows (brief description)
2. Whether it's relevant to the research question
3. Why it's relevant or not relevant
4. Quality score 1-5 (1=poor/blurry, 5=excellent/clear)

## Output Format
For each image, respond in this exact format:

IMAGE 1:
Description: [what the image shows]
Relevant: [YES/NO]
Reason: [why relevant or not]
Quality: [1-5]

IMAGE 2:
...

Be selective - only mark images as relevant if they directly support or illustrate findings related to the research question. Diagrams, data plots, and technical illustrations are often more valuable than stock photos or generic imagery.
"""
    prompt_parts.append({"text": prompt_text})

    # Add images
    valid_paths = []
    for i, img_path in enumerate(image_paths):
        path = Path(img_path)
        if not path.exists():
            continue

        try:
            img_data, mime_type = _encode_image(path)
            prompt_parts.append({"text": f"\n--- Image {i + 1}: {path.name} ---\n"})
            prompt_parts.append(
                {
                    "inline_data": {
                        "mime_type": mime_type,
                        "data": img_data,
                    }
                }
            )
            valid_paths.append(path)
        except Exception as e:
            print(f"Warning: Could not encode {path}: {e}")
            continue

    if not valid_paths:
        return []

    # Call Gemini via proxy using /v1/raw endpoint for multimodal input
    headers = {"Content-Type": "application/json"}
    if GEMINI_PROXY_KEY:
        headers["X-Proxy-Key"] = GEMINI_PROXY_KEY

    # Format for Gemini's native multimodal API via /v1/raw
    gemini_body = {
        "model": model,
        "contents": [
            {
                "parts": prompt_parts,
            }
        ],
    }

    # Retry logic for transient errors (TLS, 503, etc.)
    import time

    max_retries = 2
    last_error = None

    for attempt in range(max_retries + 1):
        try:
            response = requests.post(
                f"{GEMINI_PROXY_URL}/v1/raw",
                headers=headers,
                json=gemini_body,
                timeout=180,
                verify=False,
            )

            if response.ok:
                break

            # Retry on 5xx errors
            if response.status_code >= 500 and attempt < max_retries:
                wait_time = 2 ** (attempt + 1)
                print(f"Gemini API {response.status_code}, retrying in {wait_time}s...")
                time.sleep(wait_time)
                last_error = f"Gemini proxy error: {response.status_code} - {response.text}"
                continue

            raise Exception(f"Gemini proxy error: {response.status_code} - {response.text}")

        except requests.exceptions.RequestException as e:
            last_error = e
            if attempt < max_retries:
                wait_time = 2 ** (attempt + 1)
                print(f"Request error, retrying in {wait_time}s: {e}")
                time.sleep(wait_time)
                continue
            raise Exception(f"Gemini request failed after {max_retries + 1} attempts: {e}") from e

    if not response.ok:
        raise Exception(last_error or f"Gemini proxy error: {response.status_code}")

    data = response.json()
    if "error" in data:
        raise Exception(f"Gemini API error: {data['error']}")

    # Extract text from Gemini's native response format
    response_text = ""
    candidates = data.get("candidates", [])
    if candidates:
        parts = candidates[0].get("content", {}).get("parts", [])
        for part in parts:
            if "text" in part:
                response_text += part["text"]

    # Parse the response
    results = _parse_image_review_response(response_text, valid_paths)
    return results


def _parse_image_review_response(response_text: str, image_paths: list[Path]) -> list[dict]:
    """Parse Gemini's response into structured results."""
    results = []

    # Split by IMAGE markers
    sections = response_text.split("IMAGE ")

    for i, path in enumerate(image_paths):
        result = {
            "path": str(path),
            "relevant": False,
            "description": "",
            "relevance_reason": "",
            "quality_score": 3,
        }

        # Find the section for this image
        section_num = i + 1
        for section in sections:
            if section.startswith(f"{section_num}:") or section.startswith(f"{section_num}\n"):
                lines = section.split("\n")

                for line in lines:
                    line_lower = line.lower().strip()

                    if line_lower.startswith("description:"):
                        result["description"] = line.split(":", 1)[1].strip()
                    elif line_lower.startswith("relevant:"):
                        value = line.split(":", 1)[1].strip().upper()
                        result["relevant"] = value in ("YES", "TRUE", "Y")
                    elif line_lower.startswith("reason:"):
                        result["relevance_reason"] = line.split(":", 1)[1].strip()
                    elif line_lower.startswith("quality:"):
                        try:
                            score = int(line.split(":", 1)[1].strip()[0])
                            result["quality_score"] = max(1, min(5, score))
                        except (ValueError, IndexError):
                            pass

                break

        results.append(result)

    return results


def select_best_images(
    image_paths: list[str | Path],
    research_context: str,
    research_query: str,
    max_images: int | None = None,
    min_quality: int = 3,
) -> list[dict]:
    """
    Review all images and select the best ones for the report.

    Handles batching automatically if there are more than MAX_IMAGES_PER_BATCH.

    Args:
        image_paths: All image paths to consider
        research_context: Background context
        research_query: Research question
        max_images: Maximum number of images to select.
                    None = return ALL relevant images (default behavior).
                    Set to 2-3 to limit to top picks.
        min_quality: Minimum quality score to consider (default: 3)

    Returns:
        List of selected image results, sorted by quality score descending
    """
    if not image_paths:
        return []

    all_results = []

    # Process in batches
    paths = [Path(p) for p in image_paths]
    for i in range(0, len(paths), MAX_IMAGES_PER_BATCH):
        batch = paths[i : i + MAX_IMAGES_PER_BATCH]
        try:
            batch_results = review_images_for_relevance(batch, research_context, research_query)
            all_results.extend(batch_results)
        except Exception as e:
            print(f"Warning: Failed to review batch {i // MAX_IMAGES_PER_BATCH}: {e}")
            continue

    # Filter to relevant images with sufficient quality
    relevant = [r for r in all_results if r["relevant"] and r["quality_score"] >= min_quality]

    # Sort by quality score descending
    relevant.sort(key=lambda x: x["quality_score"], reverse=True)

    # Return all or top N
    if max_images is None:
        return relevant
    return relevant[:max_images]


if __name__ == "__main__":
    # Test with sample images
    import sys

    if len(sys.argv) < 3:
        print("Usage: python -m lib.image_review <context> <image1> [image2] ...")
        sys.exit(1)

    context = sys.argv[1]
    images = sys.argv[2:]

    results = review_images_for_relevance(
        image_paths=images,
        research_context=context,
        research_query="General research",
    )

    for r in results:
        print(f"\n{r['path']}:")
        print(f"  Description: {r['description']}")
        print(f"  Relevant: {r['relevant']}")
        print(f"  Reason: {r['relevance_reason']}")
        print(f"  Quality: {r['quality_score']}/5")
