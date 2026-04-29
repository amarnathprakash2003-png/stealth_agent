import re
import uuid
from pathlib import Path

from playwright.async_api import async_playwright, TimeoutError as PlaywrightTimeoutError

from app.errors import AgentError, BotBlockerError
from app.llm import get_llm_answer
from app.models import ApplyRequest, ApplyResponse
from app.run_logger import RunLogger


class GreenhouseAgent:
    async def run(self, request: ApplyRequest) -> ApplyResponse:
        run_id = uuid.uuid4().hex[:8]
        logger = RunLogger(run_id)

        fields_filled = []
        questions_answered = []

        run_folder = Path("runs") / run_id
        run_folder.mkdir(parents=True, exist_ok=True)

        resume_file = self._check_resume(request.applicant.resume_path)

        logger.write("start", "Application run started")

        async with async_playwright() as playwright:
            browser = await playwright.chromium.launch(
                headless=request.headless,
                slow_mo=80 if not request.headless else 0,
            )

            context = await browser.new_context(
                viewport={"width": 1366, "height": 900}
            )

            page = await context.new_page()

            try:
                await page.goto(
                    str(request.job_url),
                    wait_until="domcontentloaded",
                    timeout=request.timeout_seconds * 1000,
                )

                logger.write("open_page", str(request.job_url))

                await self._wait(page)
                await self._check_blocker(page)
                await self._open_form(page, logger)

                filled = await self._fill_applicant_fields(page, request, logger)
                fields_filled.extend(filled)

                await self._upload_resume(page, resume_file, logger)
                fields_filled.append("resume")

                answered = await self._answer_questions(page, request, logger)
                questions_answered.extend(answered)

                submit_found = await self._go_to_submit(page, logger)

                screenshot_path = run_folder / "ready_before_submit.png"
                await page.screenshot(path=str(screenshot_path), full_page=True)

                await browser.close()

                final_state = "ready_before_submit"

                if not submit_found:
                    final_state = "form_filled_submit_not_found"

                return ApplyResponse(
                    run_id=run_id,
                    status="success",
                    final_state=final_state,
                    fields_filled=fields_filled,
                    questions_answered=questions_answered,
                    screenshot_path=str(screenshot_path),
                    log_path=str(logger.log_file),
                    message="Form filled and stopped before submit click.",
                )

            except BotBlockerError as error:
                logger.write("blocked", str(error))
                await page.screenshot(path=str(run_folder / "blocked.png"), full_page=True)
                await browser.close()
                raise

            except Exception as error:
                logger.write("failed", str(error))
                await page.screenshot(path=str(run_folder / "error.png"), full_page=True)
                await browser.close()
                raise AgentError(str(error))

    def _check_resume(self, resume_path: str) -> Path:
        path = Path(resume_path)

        if not path.is_absolute():
            path = Path.cwd() / path

        if not path.exists():
            raise AgentError(f"Resume not found: {path}")

        if path.suffix.lower() != ".pdf":
            raise AgentError("Resume must be a PDF file")

        return path

    async def _wait(self, page):
        try:
            await page.wait_for_load_state("networkidle", timeout=10000)
        except PlaywrightTimeoutError:
            pass

        await page.wait_for_timeout(1000)

    async def _check_blocker(self, page):
        try:
            text = await page.locator("body").inner_text(timeout=3000)
        except Exception:
            return

        text = text.lower()

        blocked_words = [
            "captcha",
            "verify you are human",
            "are you a robot",
            "access denied",
            "security check",
            "blocked",
        ]

        for word in blocked_words:
            if word in text:
                raise BotBlockerError(f"Possible bot blocker found: {word}")

    async def _open_form(self, page, logger: RunLogger):
        labels = ["Apply for this job", "Apply now", "Apply"]

        for label in labels:
            try:
                button = page.get_by_role("button", name=re.compile(label, re.I)).first

                if await button.count() > 0 and await button.is_visible(timeout=1500):
                    await button.click()
                    logger.write("open_form", f"Clicked {label}")
                    await page.wait_for_timeout(1000)
                    return
            except Exception:
                pass

            try:
                link = page.get_by_role("link", name=re.compile(label, re.I)).first

                if await link.count() > 0 and await link.is_visible(timeout=1500):
                    await link.click()
                    logger.write("open_form", f"Clicked {label}")
                    await page.wait_for_timeout(1000)
                    return
            except Exception:
                pass

        logger.write("open_form", "Application form already visible")

    async def _fill_applicant_fields(self, page, request: ApplyRequest, logger: RunLogger):
        applicant = request.applicant
        filled = []

        fields = [
            ("first_name", applicant.first_name, [r"first\s*name"], ["#first_name", "input[name*='first_name']"]),
            ("last_name", applicant.last_name, [r"last\s*name"], ["#last_name", "input[name*='last_name']"]),
            ("email", applicant.email, [r"email"], ["#email", "input[type='email']", "input[name*='email']"]),
            ("phone", applicant.phone, [r"phone"], ["#phone", "input[type='tel']", "input[name*='phone']"]),
            ("location", applicant.location, [r"location", r"city"], ["input[name*='location']", "input[name*='city']"]),
            ("linkedin", applicant.linkedin, [r"linkedin"], ["input[name*='linkedin']", "input[id*='linkedin']"]),
            ("github", applicant.github, [r"github"], ["input[name*='github']", "input[id*='github']"]),
        ]

        for name, value, labels, selectors in fields:
            if not value:
                continue

            done = await self._fill_field(page, labels, selectors, str(value))

            if done:
                filled.append(name)
                logger.write("field_filled", name)
            else:
                logger.write("field_skipped", name)

        return filled

    async def _fill_field(self, page, labels, selectors, value: str) -> bool:
        for label in labels:
            try:
                field = page.get_by_label(re.compile(label, re.I)).first

                if await self._safe_fill(field, value):
                    return True
            except Exception:
                pass

        for selector in selectors:
            try:
                field = page.locator(selector).first

                if await self._safe_fill(field, value):
                    return True
            except Exception:
                pass

        return False

    async def _safe_fill(self, field, value: str) -> bool:
        try:
            if await field.count() == 0:
                return False

            if not await field.is_visible(timeout=1000):
                return False

            if not await field.is_enabled(timeout=1000):
                return False

            try:
                old_value = await field.input_value(timeout=1000)

                if old_value.strip():
                    return False
            except Exception:
                pass

            await field.fill(value)
            await field.page.wait_for_timeout(250)
            return True

        except Exception:
            return False

    async def _upload_resume(self, page, resume_file: Path, logger: RunLogger):
        file_input = page.locator("input[type='file']").first

        if await file_input.count() == 0:
            raise AgentError("Resume upload field was not found")

        await file_input.set_input_files(str(resume_file))
        logger.write("resume_uploaded", str(resume_file))
        await page.wait_for_timeout(1000)

    async def _answer_questions(self, page, request: ApplyRequest, logger: RunLogger):
        answered = []

        fields = page.locator("textarea, [contenteditable='true'], div[role='textbox']")
        count = await fields.count()
        logger.write("question_fields_found", str(count))

        for index in range(count):
            field = fields.nth(index)

            try:
                if not await field.is_visible(timeout=1000):
                    continue

                if not await field.is_enabled(timeout=1000):
                    continue

                if await self._field_has_value(field):
                    continue

                question = await self._get_question_text(field)

                if not question:
                    continue

                answer = self._saved_answer(question, request)

                if not answer:
                    answer, source = get_llm_answer(question, request.applicant)
                    logger.write(source, "Answer prepared for open-ended question")

                filled = await self._fill_answer_field(field, answer)

                if filled:
                    answered.append(question)
                    logger.write("question_answered", question)
                    await page.wait_for_timeout(500)

            except Exception as error:
                logger.write("question_skipped", str(error))

        if not answered:
            logger.write("question_check", "No open-ended question found")

        return answered

    async def _field_has_value(self, field) -> bool:
        value = await field.evaluate(
            """
            (el) => {
                if ("value" in el) {
                    return el.value || "";
                }

                return el.innerText || "";
            }
            """
        )

        return bool(value.strip())

    async def _fill_answer_field(self, field, answer: str) -> bool:
        tag_name = await field.evaluate("(el) => el.tagName.toLowerCase()")

        if tag_name == "textarea" or tag_name == "input":
            await field.fill(answer)
            return True

        await field.evaluate(
            """
            (el, answer) => {
                el.innerText = answer;
                el.dispatchEvent(new Event("input", { bubbles: true }));
                el.dispatchEvent(new Event("change", { bubbles: true }));
            }
            """,
            answer,
        )

        return True

    async def _get_question_text(self, field) -> str:
        raw_text = await field.evaluate(
            """
            (el) => {
                let parts = [];

                if (el.labels) {
                    for (const label of el.labels) {
                        parts.push(label.innerText || "");
                    }
                }

                parts.push(el.getAttribute("aria-label") || "");
                parts.push(el.placeholder || "");

                let parent = el.parentElement;
                let count = 0;

                while (parent && count < 6) {
                    parts.push(parent.innerText || "");
                    parent = parent.parentElement;
                    count++;
                }

                return parts.join("\\n");
            }
            """
        )

        lines = self._clean_lines(raw_text)
        question = self._pick_question_line(lines)

        return question

    def _clean_lines(self, text: str):
        lines = []
        seen = set()

        for line in text.splitlines():
            clean_line = line.replace("*", "").strip()
            clean_line = re.sub(r"\s+", " ", clean_line)

            if not clean_line:
                continue

            key = clean_line.lower()

            if key in seen:
                continue

            seen.add(key)
            lines.append(clean_line)

        return lines

    def _pick_question_line(self, lines):
        best_line = ""
        best_score = 0

        skip_words = [
            "first name",
            "last name",
            "email",
            "phone",
            "resume",
            "cv",
            "cover letter",
            "linkedin",
            "github",
            "submit",
            "apply",
        ]

        question_words = [
            "why",
            "how",
            "what",
            "tell",
            "describe",
            "explain",
            "share",
            "please describe",
        ]

        for line in lines:
            lower_line = line.lower()

            if lower_line in skip_words:
                continue

            if len(line) < 10:
                continue

            score = 0

            if "?" in line:
                score += 4

            for word in question_words:
                if lower_line.startswith(word) or word in lower_line:
                    score += 3

            if "experience" in lower_line:
                score += 2

            if score > best_score:
                best_score = score
                best_line = line

        if not best_line:
            return ""

        return self._clean_question(best_line)

    def _clean_question(self, text: str) -> str:
        parts = []
        seen = set()

        for part in text.split("."):
            clean_part = part.strip()

            if not clean_part:
                continue

            key = clean_part.lower()

            if key in seen:
                continue

            seen.add(key)
            parts.append(clean_part)

        question = ". ".join(parts)

        if question:
            question = question + "."

        return question

    def _saved_answer(self, question: str, request: ApplyRequest):
        question = question.lower()

        for key, value in request.applicant.extra_answers.items():
            if key.lower() in question:
                return value

        return None

    async def _go_to_submit(self, page, logger: RunLogger) -> bool:
        names = ["Submit application", "Submit Application", "Submit"]

        for name in names:
            try:
                button = page.get_by_role("button", name=re.compile(name, re.I)).first

                if await button.count() > 0 and await button.is_visible(timeout=1500):
                    await button.scroll_into_view_if_needed()
                    logger.write("submit_found", name)
                    return True
            except Exception:
                pass

        logger.write("submit_not_found", "Submit button was not found")
        return False