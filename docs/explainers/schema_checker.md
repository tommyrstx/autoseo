# Schema checker (`scripts/schema_checker.py`)

## 1. What problem it solves
Structured data (JSON-LD) is how pages qualify for rich results like article info, video thumbnails and FAQs. It breaks silently: one missing comma and Google ignores the whole block. This checks every page has the schema it should, that it is valid, and that it is complete.

## 2. What goes in and what comes out
- **In:** every working page in the live sitemap.
- **Out:** `outputs/latest/schema_checker.json` with one row per page: types found, types missing, missing properties, invalid JSON yes or no, a plain-English fix, a matrix of page against type, and a **ready-to-paste JSON-LD snippet** for each missing type.

## 3. How it decides
1. Read every `<script type="application/ld+json">` block. If it is not valid JSON, flag it and record the error message and line.
2. **Expected types per page:**
   - Home page: Organization + WebSite
   - Blog pages (pillars and spokes): BlogPosting or Article + BreadcrumbList
   - A YouTube, Vimeo or `<video>` embed: VideoObject
   - An H2 or H3 containing "FAQ" or "Frequently asked": FAQPage
3. **Required properties:**
   - BlogPosting/Article: `headline`, `datePublished`, `author`, `image`
   - VideoObject: `name`, `thumbnailUrl`, `uploadDate`, `description`
   - FAQPage: at least one Question with an Answer
4. **Snippets:** for each missing type it builds JSON-LD filled with the page's own H1, its date from the sitemap, its video URL or its real FAQ questions. Anything it cannot know (image URL, author) is left as a clear placeholder.

## 4. The three most important lines

```python
blocks.append({"raw": raw, "data": None, "error": f"{e.msg} (line {e.lineno})"})
```
(in `crawler.py`) Invalid JSON is caught and kept with its error message, so the fix note can say exactly what is wrong.

```python
missing_types = [t for t in expected if not has_type(found, t)]
```
The whole check in one line: what the page should have, minus what it does have.

```python
if any(word in h.get_text().lower() for word in RULES["faq_heading_words"]):
```
Detects an FAQ section from the page content itself, so FAQ schema is only expected where there really is an FAQ.

## 5. Interview question
**"Google cut back FAQ rich results. Why still check for FAQPage?"**
FAQ rich results now show mainly for authoritative government and health sites, but the markup still helps machines understand the page, and the check is driven by config. If a client decides FAQ schema is not worth it, I would remove it from the expected types in one line rather than change the code.
