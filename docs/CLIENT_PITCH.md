# Client Pitch

## One paragraph (for a non-technical client)

We built a platform that lets you upload your own documents — policies, SOPs, product specs, support guides, anything in text or PDF — and ask questions about them in plain English. The system finds the most relevant passages from your documents, generates a clear answer, and shows you exactly which passages it used and how confident it was. Unlike a generic AI assistant that might make things up, every answer is grounded in your actual content, with the source visible. Behind the scenes, the platform tracks every question asked, how long it took to answer, what it cost, and whether it pulled from a cache or made a fresh AI call — so you always have full visibility and control over usage and spend. It is ready to connect to your documents today, and it can be white-labelled and embedded into your existing tools or workflows.

---

## Expanded version (for a technical decision-maker)

**The problem you have today:** Your team's knowledge is locked in documents that are hard to search. You either pay people to read through files manually, rely on imprecise keyword search, or use a generic AI that hallucinates answers because it doesn't know your specific content.

**What this platform does:** It creates a private, document-grounded AI assistant that only answers from your content. You upload your documents once. The platform breaks them into indexed segments, embeds them into a semantic search index, and answers questions by finding the most relevant segments and generating a response that cites its sources. The answer always comes with the exact passage it used, so your team can verify it instantly.

**Why it is more reliable than a general chatbot:** The system is designed to say "I don't have enough information" when your documents don't cover a question, rather than generating a plausible-sounding wrong answer. Every response shows which document section was used and a relevance score, so trust is built through transparency, not just fluency.

**Operational visibility:** A live dashboard shows every query made, response time, estimated cost, and cache efficiency. You can see whether questions are being answered from cache (no cost) or requiring new AI calls, track total spend in real time, and inspect the full detail of any API call. This is the kind of observability a CTO or ops lead needs before committing to AI in a production workflow.

**Cost:** The system is engineered to minimise AI API spend. An embedding cache means repeated or similar questions cost nothing after the first answer. The embedding model chosen is production-grade but 5× cheaper than the premium alternative with no meaningful quality loss for business documents. We track cost per call to the sixth decimal place.

**Next steps:** We can have a pilot running against your documents within a week. The system is configurable — chunk size, retrieval depth, model, rate limits — and all settings are documented and changeable without code changes.
