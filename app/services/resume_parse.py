"""Resume bytes to a validated ResumeParseResult. Extraction is mechanical
and lives in utils; this is the orchestration around the model call."""

from __future__ import annotations

from urllib.parse import urlsplit

from app.core.llm.base import BaseLLMProvider, LLMInvalidResponseError
from app.schemas.resume import ProjectEntry, ResumeParseResult
from app.utils.resume_text import extract_text

_PROMPT = (
    "Extract the candidate's details from this resume.\n\n"
    "Rules:\n"
    "- Use only what the resume says. Do not infer, complete, or invent a "
    "value not written there.\n"
    "- Omit any field the resume doesn't give you.\n"
    "- Keep dates in the resume's own wording.\n"
    "- skills is individual technologies and disciplines listed, not "
    "whole sentences.\n"
    "- summary is the resume's own summary, profile, or objective section, "
    "copied as written. Omit if the resume has no such section. Do not "
    "write one from the rest of the resume.\n"
    "- projects is personal, academic, or side projects the resume lists "
    "under their own heading. Work done for an employer belongs in "
    "work_history, not here. For each project, url is only for its source "
    "code on a code host such as GitHub, GitLab, or Bitbucket. Any other "
    "website, such as the product's own site, a demo, or an app store page, "
    "is live_url. If a project's only link is a website, set live_url and "
    "omit url. company is present only when the project was built for a "
    "named organization.\n"
    "- certificates is certifications, credentials, awards, and achievements.\n"
    "- languages is spoken or written languages. Map proficiency to exactly "
    "beginner, intermediate, professional, fluent, or native.\n\n"
    "Resume:\n{text}"
)

# Below this, a resume is too sparse for an empty extraction to be evidence of
# anything. Above it, extracting nothing at all means the model failed, not
# that the resume said nothing.
_MIN_TEXT_FOR_EMPTINESS_CHECK = 200

_CODE_HOSTS = (
    "github.com",
    "gitlab.com",
    "bitbucket.org",
    "codeberg.org",
    "sourceforge.net",
    "sr.ht",
    "dev.azure.com",
)
# A company's own code server, such as git.company.com.
_CODE_SUBDOMAINS = frozenset({"git", "github", "gitlab", "gitea", "bitbucket"})


async def parse_resume(
    *, data: bytes, content_type: str, provider: BaseLLMProvider
) -> ResumeParseResult:
    """Raises the extraction errors from utils.resume_text, or an LLMError if
    the model fails, truncates, or returns an unusable extraction. The file is
    never written anywhere: the text is extracted, used, and dropped with this
    call."""
    text = extract_text(data, content_type)
    result = await provider.generate_structured(_PROMPT.format(text=text), ResumeParseResult)
    _reject_empty_extraction(result, text)
    for project in result.projects:
        _sort_project_links(project)
    return result


def _host(link: str | None) -> str | None:
    """None when the text is not a web address. Resumes often leave out the scheme."""
    text = (link or "").strip()
    try:
        host = urlsplit(text if "://" in text else f"https://{text}").hostname or ""
    except ValueError:
        return None
    return host if "." in host and " " not in host else None


def _is_code_host(host: str) -> bool:
    if any(host == known or host.endswith(f".{known}") for known in _CODE_HOSTS):
        return True
    labels = host.split(".")
    return len(labels) > 2 and labels[0] in _CODE_SUBDOMAINS


def _sort_project_links(project: ProjectEntry) -> None:
    """The model sometimes files a product's website as its repository, whatever the
    prompt says, so the host decides. Two different links of the same kind are left
    alone: nothing here can tell which one is wrong."""
    url, live_url = (project.url or "").strip(), (project.live_url or "").strip()
    url_host, live_host = _host(url), _host(live_url)
    url_is_site = url_host is not None and not _is_code_host(url_host)
    live_is_code = live_host is not None and _is_code_host(live_host)

    if (url_is_site and (live_is_code or not live_url)) or (live_is_code and not url):
        project.url, project.live_url = live_url or None, url or None
    elif url_is_site and url.rstrip("/").casefold() == live_url.rstrip("/").casefold():
        project.url = None


def _reject_empty_extraction(result: ResumeParseResult, text: str) -> None:
    """The one completeness rule that holds for every resume. Section-level
    rules do not: a resume can legitimately omit education, work history, or
    anything else, and failing those parses would be worse than the bug this
    guards against."""
    if len(text.strip()) < _MIN_TEXT_FOR_EMPTINESS_CHECK:
        return
    if result.model_dump(exclude_defaults=True):
        return
    raise LLMInvalidResponseError(
        "Model extracted nothing from a resume that has text in it",
        details={"resume_text_length": len(text.strip())},
    )
