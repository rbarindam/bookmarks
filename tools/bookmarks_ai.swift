import Foundation
import FoundationModels

// Lightweight CLI bridge for Apple Intelligence on-device FoundationModels (macOS 26/27+).
// Modes:
//   bookmarks-ai status
//   bookmarks-ai route   (reads JSON from stdin)
//   bookmarks-ai extract (reads JSON from stdin)
//   bookmarks-ai brief   (reads JSON from stdin)

private func writeJSON(_ obj: [String: Any], exitCode: Int32 = 0) -> Never {
    if let data = try? JSONSerialization.data(withJSONObject: obj, options: [.sortedKeys]),
       let str = String(data: data, encoding: .utf8) {
        print(str)
    } else {
        print("{\"ok\":false,\"error\":\"JSON serialization failed\"}")
    }
    fflush(stdout)
    exit(exitCode)
}

private func readStdinJSON() -> [String: Any] {
    let data = FileHandle.standardInput.readDataToEndOfFile()
    guard !data.isEmpty,
          let obj = try? JSONSerialization.jsonObject(with: data) as? [String: Any] else {
        writeJSON(["ok": false, "error": "Invalid JSON input on stdin"], exitCode: 1)
    }
    return obj
}

private func availabilityInfo(_ model: SystemLanguageModel) -> (Bool, String) {
    switch model.availability {
    case .available:
        return (true, "available")
    case .unavailable(let reason):
        switch reason {
        case .deviceNotEligible:
            return (false, "deviceNotEligible")
        case .appleIntelligenceNotEnabled:
            return (false, "appleIntelligenceNotEnabled")
        case .modelNotReady:
            return (false, "modelNotReady")
        @unknown default:
            return (false, "unavailable")
        }
    @unknown default:
        return (false, "unavailable")
    }
}

private func makeSession(
    instructions: String,
    permissiveOnDevice: Bool = false
) -> (session: LanguageModelSession?, label: String, avail: Bool, reason: String) {
    let model = permissiveOnDevice
        ? SystemLanguageModel(useCase: .general, guardrails: .permissiveContentTransformations)
        : SystemLanguageModel.default
    let (avail, reason) = availabilityInfo(model)
    guard avail else {
        return (nil, "Apple Intelligence (On-Device)", false, reason)
    }
    return (LanguageModelSession(model: model, instructions: instructions), "Apple Intelligence (On-Device)", true, "available")
}

private func strProp(_ name: String, _ desc: String, optional: Bool = true) -> DynamicGenerationSchema.Property {
    DynamicGenerationSchema.Property(
        name: name,
        description: desc,
        schema: DynamicGenerationSchema(type: String.self),
        isOptional: optional
    )
}

private func intProp(_ name: String, _ desc: String, optional: Bool = true) -> DynamicGenerationSchema.Property {
    DynamicGenerationSchema.Property(
        name: name,
        description: desc,
        schema: DynamicGenerationSchema(type: Int.self),
        isOptional: optional
    )
}

private func doubleProp(_ name: String, _ desc: String, optional: Bool = true) -> DynamicGenerationSchema.Property {
    DynamicGenerationSchema.Property(
        name: name,
        description: desc,
        schema: DynamicGenerationSchema(type: Double.self),
        isOptional: optional
    )
}

private func boolProp(_ name: String, _ desc: String, optional: Bool = true) -> DynamicGenerationSchema.Property {
    DynamicGenerationSchema.Property(
        name: name,
        description: desc,
        schema: DynamicGenerationSchema(type: Bool.self),
        isOptional: optional
    )
}

private func enumProp(_ name: String, _ desc: String, _ choices: [String], optional: Bool = false) -> DynamicGenerationSchema.Property {
    DynamicGenerationSchema.Property(
        name: name,
        description: desc,
        schema: DynamicGenerationSchema(name: "\(name)_enum", anyOf: choices),
        isOptional: optional
    )
}

private func compactJSON(_ value: Any) -> String {
    guard JSONSerialization.isValidJSONObject(value),
          let data = try? JSONSerialization.data(withJSONObject: value, options: []),
          let s = String(data: data, encoding: .utf8) else {
        return String(describing: value)
    }
    return s
}

private func parseGeneratedJSON(_ raw: GeneratedContent) -> [String: Any] {
    let text = raw.jsonString
    if let data = text.data(using: .utf8),
       let obj = try? JSONSerialization.jsonObject(with: data) as? [String: Any] {
        return obj
    }
    return ["raw": text]
}

private func routeSchema() throws -> GenerationSchema {
    let skills = [
        "add_item",
        "set_status",
        "edit_item",
        "add_link",
        "remove_link",
        "remove_items",
        "refresh_items",
        "move_items",
        "organize",
        "prune_orphans",
        "verify",
        "filter_view",
        "help_chat",
    ]
    let root = DynamicGenerationSchema(
        name: "RouteDecision",
        description: "Single best skill to execute for the user's bookmark command.",
        properties: [
            enumProp("skill", "Exact skill name matching the user's intent.", skills, optional: false),
            enumProp("target_scope", "current = active modal item or currently filtered/visible items on screen; named = user named a specific title/folder; all = explicitly the entire catalog; none = not targeting existing items (e.g. add/organize/verify/prune).", ["current", "named", "all", "none"], optional: false),
            strProp("target_query", "Short title or keyword only when target_scope is named; otherwise empty string.", optional: true),
            enumProp("confidence", "How clear the intent is.", ["high", "medium", "low"], optional: false),
            strProp("reason", "Very brief reason (under 12 words).", optional: false),
        ]
    )
    return try GenerationSchema(root: root, dependencies: [])
}

private func extractSchema(for skill: String) throws -> GenerationSchema {
    let typeEnum = ["auto", "movie", "series", "anime", "anime-movie", "book", "audio", "podcast", "app", "story", "video", "link"]
    let statusEnum = ["wishlisted", "in-progress", "complete", "abandoned", "bookmarked"]
    let statusAutoEnum = ["auto"] + statusEnum
    let linkKindEnum = ["auto", "buy", "watch", "read", "listen", "link"]

    let root: DynamicGenerationSchema
    switch skill {
    case "add_item":
        root = DynamicGenerationSchema(
            name: "AddItemArgs",
            description: "Fields for adding a new bookmark. Omit unknown optional fields.",
            properties: [
                strProp("title", "Actual short item name ONLY (1 to 6 words, no quotes). If a name appears in quotes, use that exact name. Strip command words ('add', 'save', 'bookmark', 'to wishlist') AND media-type words ('anime', 'movie', 'film', 'series', 'show', 'book', 'podcast'). Example: 'add Plunderer anime' -> title='Plunderer', type='anime'.", optional: false),
                strProp("url", "Exact http/https URL from extracted_urls if provided.", optional: true),
                enumProp("type", "Item type. An app/tool/tracker to build -> app. Use auto when only a URL is given or unsure.", typeEnum, optional: false),
                enumProp("status", "Status. watched/read/listened/used/built -> complete; watching/reading/listening/testing/building -> in-progress; wishlist/to-watch/to-read/to-build/want to build -> wishlisted; abandoned/dropped -> abandoned; rewatch/bookmarked/save to return -> bookmarked; otherwise auto.", statusAutoEnum, optional: false),
                strProp("folder", "Leave EMPTY unless the user explicitly names a destination folder. Note: 'bookmark' does NOT mean 'Books'.", optional: true),
                intProp("year", "ONLY if an exact 4-digit year literally appears in the user prompt. Otherwise omit.", optional: true),
                doubleProp("rating", "ONLY if an explicit 0..10 rating literally appears in the user prompt. Otherwise omit.", optional: true),
                strProp("date_text", "Leave EMPTY unless the user explicitly mentions a date or relative time.", optional: true),
                strProp("notes", "Extra personal context beyond the title, status, and date (format like 3D/IMAX, venue/theater/mall, who recommended it, or where experienced). Leave empty if none.", optional: true),
                strProp("tags", "Up to 4 short lowercase comma-separated tags matching the topic.", optional: true),
                strProp("meta", "Author or short subtitle if mentioned.", optional: true),
                strProp("franchise", "Anime franchise name if mentioned.", optional: true),
                strProp("summary", "Crisp 2-sentence summary covering ALL key features, use cases, and examples mentioned in the prompt.", optional: true),
                strProp("flow", "Leave EMPTY unless the user explicitly wrote arrow-separated pipeline steps.", optional: true),
                strProp("stack", "Short technology names only (comma-separated) if mentioned. Never paste a full sentence.", optional: true),
            ]
        )
    case "set_status":
        root = DynamicGenerationSchema(
            name: "SetStatusArgs",
            description: "Fields for changing an item's status with optional date.",
            properties: [
                strProp("target_id", "Exact id from candidate_items or modal_item if one matches; else empty.", optional: true),
                strProp("target_query", "Title phrase from prompt if target_scope is named.", optional: true),
                enumProp("status", "Canonical status: complete (watched/read/listened/used/finished), in-progress (watching/reading/listening/testing), wishlisted (wishlist/to watch/to read/to listen/plan), abandoned (abandoned/dropped/dnf/quit), bookmarked (rewatch/reread/return to/bookmarked).", statusEnum, optional: false),
                strProp("date_text", "Leave EMPTY unless the user explicitly mentions a date or relative time.", optional: true),
                strProp("note", "Extra personal context beyond the title, status, and date (format, venue, theater, edition, or short comment). Leave empty if none.", optional: true),
            ]
        )
    case "edit_item":
        root = DynamicGenerationSchema(
            name: "EditItemArgs",
            description: "Fields to edit on an existing bookmark. Only fill fields the user asked to change.",
            properties: [
                strProp("target_id", "Exact id from candidate_items or modal_item if one matches.", optional: true),
                strProp("target_query", "Title phrase if named.", optional: true),
                strProp("title", "New title if renaming.", optional: true),
                strProp("folder", "New folder if moving.", optional: true),
                intProp("year", "New 4-digit year if requested.", optional: true),
                doubleProp("rating", "New rating 0..10 if requested.", optional: true),
                strProp("notes", "New personal note text.", optional: true),
                boolProp("clear_notes", "True only if user wants to delete/clear notes.", optional: true),
                strProp("summary", "New description text if explicitly provided.", optional: true),
                strProp("add_tags", "Comma-separated tags to add.", optional: true),
                strProp("remove_tags", "Comma-separated tags to remove.", optional: true),
                strProp("date_text", "Status date phrase from prompt if changing status date.", optional: true),
                strProp("added_date_text", "Added date phrase if changing when item was added.", optional: true),
                boolProp("nsfw", "Set privacy blur flag if asked.", optional: true),
                boolProp("refresh_thumbnail", "True if asked to re-fetch cover/poster/thumbnail.", optional: true),
                strProp("flow", "New app diagram flow if requested.", optional: true),
                strProp("stack", "New app tech stack comma-separated if requested.", optional: true),
            ]
        )
    case "add_link":
        root = DynamicGenerationSchema(
            name: "AddLinkArgs",
            description: "Attach a purchase/watch/read/listen/extra link to an item.",
            properties: [
                strProp("target_id", "Exact id from candidate_items or modal_item if matched.", optional: true),
                strProp("target_query", "Title phrase if named.", optional: true),
                strProp("url", "Exact URL from extracted_urls.", optional: false),
                strProp("label", "Leave empty unless user explicitly requested a custom label name.", optional: true),
                enumProp("kind", "Purpose of the link.", linkKindEnum, optional: false),
            ]
        )
    case "remove_link":
        root = DynamicGenerationSchema(
            name: "RemoveLinkArgs",
            description: "Remove a custom link from an item.",
            properties: [
                strProp("target_id", "Exact id from candidate_items or modal_item if matched.", optional: true),
                strProp("target_query", "Title phrase if named.", optional: true),
                strProp("match", "Link label, domain, or URL fragment to remove (e.g. 'amazon').", optional: false),
            ]
        )
    case "remove_items":
        root = DynamicGenerationSchema(
            name: "RemoveItemsArgs",
            description: "Delete one named item or the current filtered/modal items.",
            properties: [
                enumProp("scope", "current = delete active modal item or currently filtered visible items ('these','this','them','all' when filtered); named = delete specific named item; all = entire catalog.", ["current", "named", "all"], optional: false),
                strProp("target_id", "Exact id from candidate_items or modal_item if matched.", optional: true),
                strProp("target_query", "Title phrase only when scope is named.", optional: true),
                intProp("year", "Year to disambiguate duplicate titles if given.", optional: true),
            ]
        )
    case "refresh_items":
        root = DynamicGenerationSchema(
            name: "RefreshItemsArgs",
            description: "Refresh ratings, episode info, descriptions, and optionally thumbnails.",
            properties: [
                enumProp("scope", "current = active modal item or currently visible filtered items; named = specific named item; all = everything.", ["current", "named", "all"], optional: false),
                strProp("target_id", "Exact id from candidate_items or modal_item if matched.", optional: true),
                strProp("target_query", "Title phrase only when scope is named.", optional: true),
                boolProp("thumbnails", "True only if user explicitly asked to re-download posters/thumbnails/covers.", optional: true),
            ]
        )
    case "move_items":
        root = DynamicGenerationSchema(
            name: "MoveItemsArgs",
            description: "Move an item, current filtered items, or an entire folder into another folder.",
            properties: [
                enumProp("scope", "current = modal item or visible filtered items; named = specific item; from_folder = whole folder.", ["current", "named", "from_folder"], optional: false),
                strProp("target_id", "Exact id from candidate_items or modal_item if matched.", optional: true),
                strProp("target_query", "Title phrase when scope is named.", optional: true),
                strProp("from_folder", "Source folder when scope is from_folder.", optional: true),
                strProp("to_folder", "Destination folder name (e.g. Books, Movies, Videos/Tech).", optional: false),
                strProp("franchise", "Anime franchise name if grouping anime.", optional: true),
            ]
        )
    case "filter_view":
        root = DynamicGenerationSchema(
            name: "FilterViewArgs",
            description: "Filter or search the UI view, or clear filters.",
            properties: [
                strProp("query", "Search keyword if requested.", optional: true),
                strProp("folder", "Folder name to open if requested.", optional: true),
                strProp("type", "Item type filter if requested (movie, series, anime, book, audio, podcast, app, story, video, link).", optional: true),
                strProp("status", "Status filter if requested (wishlisted, in-progress, complete, abandoned, bookmarked).", optional: true),
                strProp("tag", "Hashtag without # if requested.", optional: true),
                boolProp("clear", "True if user wants to clear filters / show everything.", optional: true),
            ]
        )
    case "organize":
        root = DynamicGenerationSchema(
            name: "OrganizeArgs",
            description: "Organize catalog folders or group items inside a specific folder into topical subfolders.",
            properties: [
                strProp("target_folder", "Root folder to organize into subfolders (e.g. 'Books', 'Videos', 'Movies'). Leave empty for general cleanup.", optional: true),
                strProp("subfolders", "Comma-separated subfolder names if the user named categories (e.g. 'Finance, Psychology, Personal Relationships'). Leave empty if none specified.", optional: true),
            ]
        )
    case "help_chat":
        root = DynamicGenerationSchema(
            name: "HelpChatArgs",
            description: "Short helpful reply grounded only in provided context.",
            properties: [
                strProp("reply", "One or two concise sentences answering or asking for clarification.", optional: false),
            ]
        )
    default:
        root = DynamicGenerationSchema(
            name: "EmptyArgs",
            description: "No extra arguments needed.",
            properties: [
                boolProp("confirmed", "Always true.", optional: false),
            ]
        )
    }
    return try GenerationSchema(root: root, dependencies: [])
}

private func runRoute(_ payload: [String: Any]) async {
    let instructions = """
    You route plain-text commands for a local bookmark manager called Bookmarks.
    Understand typos (e.g. "reogranize" -> organize, "whishlist" -> add_item/set_status).
    Rules:
    - Adding/saving a new URL, movie, show, book, podcast, app idea (including "add X, mark watched ..." or "watched <NEW TITLE> ...") -> add_item (target_scope: none).
    - Changing status of an EXISTING item (watched, read, listened, used, watching, reading, listening, testing, wishlist, to watch, abandoned, dropped, rewatch, bookmarked) -> set_status.
    - Adding a watch/buy/read/listen/extra URL to an EXISTING item (especially when a URL and context exist, or prompt says "add link", "amazon link", "where to watch") -> add_link.
    - Removing a link from an item -> remove_link.
    - Renaming, rating, notes, tags, changing date, summary, nsfw, diagram -> edit_item.
    - Deleting/removing bookmark(s) -> remove_items.
    - Updating ratings, episodes, metadata, description -> refresh_items.
    - Moving specific item(s) to one named folder -> move_items.
    - Organizing, categorizing, grouping, or cleaning folders (including "organize books folder", "group books into finance, psychology", "clean up folders") -> organize (target_scope: none).
    - Deleting unused/orphan thumbnail files -> prune_orphans (target_scope: none).
    - Checking catalog integrity / health -> verify (target_scope: none).
    - Showing, filtering, searching items in the UI -> filter_view (target_scope: none).
    - Questions or unclear requests -> help_chat.
    Context rule:
    - If the prompt says "this", "it", "these", "them", "remove all", or gives NO item name while modal_item is present or active filters exist, set target_scope to "current".
    - If the user names a specific title/item (like "hidden figures", "Dune"), set target_scope to "named" and put that name in target_query.
    - If no modal, no filters, and user literally asks for the whole catalog (e.g. "refresh everything"), set target_scope to "all".
    """

    let made = makeSession(instructions: instructions)
    guard made.avail, let session = made.session else {
        writeJSON(["ok": false, "available": false, "reason": made.reason], exitCode: 2)
    }

    var cleanPayload = payload
    cleanPayload.removeValue(forKey: "backend")
    let promptStr = "Request JSON:\n\(compactJSON(cleanPayload))"
    do {
        let schema = try routeSchema()
        let options = GenerationOptions(samplingMode: .greedy, maximumResponseTokens: 160)
        let response = try await session.respond(to: promptStr, schema: schema, options: options)
        var result = parseGeneratedJSON(response.content)
        result["ok"] = true
        result["available"] = true
        result["model"] = made.label
        writeJSON(result)
    } catch {
        writeJSON(["ok": false, "available": true, "error": String(describing: error)], exitCode: 1)
    }
}

private func runExtract(_ payload: [String: Any]) async {
    guard let skill = payload["skill"] as? String else {
        writeJSON(["ok": false, "error": "Missing 'skill'"], exitCode: 1)
    }

    let instructions = """
    Extract structured arguments for the Bookmarks skill "\(skill)".
    Rules:
    - Copy URLs verbatim from extracted_urls; never invent or alter URLs.
    - Copy exact id from candidate_items or modal_item into target_id only when clearly matching.
    - Copy date phrases verbatim into date_text (like "2 days ago", "yesterday", "Nov 3rd"). NEVER calculate dates.
    - For add_link, leave label empty unless the user explicitly asked for a specific custom label.
    - Use canonical statuses: wishlisted, in-progress, complete, abandoned, bookmarked.
    - Leave unspecified optional fields omitted or empty.
    """

    let made = makeSession(instructions: instructions)
    guard made.avail, let session = made.session else {
        writeJSON(["ok": false, "available": false, "reason": made.reason], exitCode: 2)
    }

    var cleanPayload = payload
    cleanPayload.removeValue(forKey: "backend")
    let promptStr = "Context & prompt JSON:\n\(compactJSON(cleanPayload))"
    do {
        let schema = try extractSchema(for: skill)
        let options = GenerationOptions(samplingMode: .greedy, maximumResponseTokens: 380)
        let response = try await session.respond(to: promptStr, schema: schema, options: options)
        var result = parseGeneratedJSON(response.content)
        result["ok"] = true
        result["available"] = true
        result["skill"] = skill
        result["model"] = made.label
        writeJSON(result)
    } catch {
        writeJSON(["ok": false, "available": true, "error": String(describing: error)], exitCode: 1)
    }
}

private func runCategorize(_ payload: [String: Any]) async {
    let folder = (payload["folder"] as? String) ?? "Books"
    let userPrompt = (payload["prompt"] as? String) ?? ""
    let suggested = (payload["suggested_subfolders"] as? [String]) ?? []
    let items = (payload["items"] as? [[String: Any]]) ?? []
    guard !items.isEmpty else {
        writeJSON(["ok": true, "available": true, "assignments": []])
    }

    let suggestedLine = suggested.isEmpty
        ? "Create 3 to 5 clean, short Title Case topic subfolders (1-2 words each, e.g. Finance, Psychology, Relationships, Strategy, Fiction)."
        : "Prefer these user-requested subfolders: \(suggested.joined(separator: ", ")). You may create 1 or 2 additional short Title Case subfolders ONLY if an item clearly does not fit any requested subfolder."

    let instructions = """
    You organize items inside the Bookmarks folder "\(folder)" into clear topical subfolders.
    Rules:
    - Assign EVERY item in items by copying its exact "id".
    - \(suggestedLine)
    - Use consistent Title Case subfolder names without slashes (e.g. "Finance", "Psychology", "Personal Relationships").
    - Do NOT invent new item ids. Do NOT leave items ungrouped unless they truly belong in a general misc category (prefer a fitting folder or "General").
    """

    let assignmentSchema = DynamicGenerationSchema(
        name: "FolderAssignment",
        description: "Mapping of one item id to its best subfolder name.",
        properties: [
            strProp("id", "Exact item id from the input list.", optional: false),
            strProp("subfolder", "Short Title Case subfolder name (no slashes).", optional: false),
        ]
    )
    let root = DynamicGenerationSchema(
        name: "CategorizeResult",
        description: "Subfolder assignments for every item.",
        properties: [
            DynamicGenerationSchema.Property(
                name: "assignments",
                description: "One entry per input item.",
                schema: DynamicGenerationSchema(arrayOf: assignmentSchema, minimumElements: 1, maximumElements: max(1, items.count)),
                isOptional: false
            ),
        ]
    )

    let made = makeSession(instructions: instructions)
    guard made.avail, let session = made.session else {
        writeJSON(["ok": false, "available": false, "reason": made.reason], exitCode: 2)
    }

    let promptStr = "User request: \(userPrompt)\nItems JSON:\n\(compactJSON(items))"
    do {
        let schema = try GenerationSchema(root: root, dependencies: [])
        let options = GenerationOptions(samplingMode: .greedy, maximumResponseTokens: 700)
        let response = try await session.respond(to: promptStr, schema: schema, options: options)
        var result = parseGeneratedJSON(response.content)
        result["ok"] = true
        result["available"] = true
        result["model"] = made.label
        writeJSON(result)
    } catch {
        writeJSON(["ok": false, "available": true, "error": String(describing: error)], exitCode: 1)
    }
}

private func runDiagram(_ payload: [String: Any]) async {
    let title = (payload["title"] as? String) ?? ""
    let description = (payload["description"] as? String) ?? ""
    let instructions = """
    You design a concise, domain-specific software architecture diagram for an app idea.
    Rules:
    - Produce 3 to 4 concrete, meaningful pipeline steps tailored to THIS specific app (never generic words like 'Capture Input', 'Core Engine', 'Clean Interface', or single letters).
    - Each step needs: label (2-3 words max, under 22 chars), detail (4-7 words max, under 40 chars), and group from the enum.
    - subtitle: one concise line under 72 chars describing the app's purpose.
    - stack: 2 to 4 short tags (e.g. technologies or capabilities mentioned in the description, each under 14 chars).
    """

    let made = makeSession(instructions: instructions)
    guard made.avail, let session = made.session else {
        writeJSON(["ok": false, "available": false, "reason": made.reason], exitCode: 2)
    }

    let stepSchema = DynamicGenerationSchema(
        name: "DiagramStep",
        description: "One concrete architecture component.",
        properties: [
            strProp("label", "Short concrete component name (under 22 chars).", optional: false),
            strProp("detail", "Brief role of this component (under 40 chars).", optional: false),
            enumProp("group", "Color category.", ["input", "core", "ai", "db", "storage", "worker", "api", "ui", "output"], optional: false),
        ]
    )
    let root = DynamicGenerationSchema(
        name: "AppDiagram",
        description: "Tailored architecture blueprint.",
        properties: [
            strProp("subtitle", "One crisp tagline under 72 chars.", optional: false),
            DynamicGenerationSchema.Property(
                name: "steps",
                description: "3 to 4 ordered components flowing left to right.",
                schema: DynamicGenerationSchema(arrayOf: stepSchema, minimumElements: 3, maximumElements: 4),
                isOptional: false
            ),
            DynamicGenerationSchema.Property(
                name: "stack",
                description: "2 to 4 short tech/capability badges.",
                schema: DynamicGenerationSchema(arrayOf: DynamicGenerationSchema(type: String.self), minimumElements: 1, maximumElements: 4),
                isOptional: false
            ),
        ]
    )

    let promptStr = "App Title: \(title)\nApp Description:\n\(description)"
    do {
        let schema = try GenerationSchema(root: root, dependencies: [])
        let options = GenerationOptions(samplingMode: .greedy, maximumResponseTokens: 320)
        let response = try await session.respond(to: promptStr, schema: schema, options: options)
        var result = parseGeneratedJSON(response.content)
        result["ok"] = true
        result["available"] = true
        writeJSON(result)
    } catch {
        writeJSON(["ok": false, "available": true, "error": String(describing: error)], exitCode: 1)
    }
}

private func runBrief(_ payload: [String: Any]) async {
    let title = (payload["title"] as? String) ?? ""
    let text = (payload["text"] as? String) ?? ""
    let maxChars = (payload["max_chars"] as? Int) ?? 300
    guard !text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else {
        writeJSON(["ok": true, "summary": ""])
    }

    let instructions = """
    You rewrite descriptions into concise, natural summaries for a personal bookmark card.
    Write 1 to 2 complete sentences under \(maxChars) characters total.
    Use ONLY facts present in the provided text. Do NOT add opinions, markdown, bullets, quotes, or filler like "Here is a summary:".
    End on a clean full sentence with a period.
    """

    let made = makeSession(instructions: instructions, permissiveOnDevice: true)
    guard made.avail, let session = made.session else {
        writeJSON(["ok": false, "available": false, "reason": made.reason], exitCode: 2)
    }

    let promptStr = "Title: \(title)\nSource text:\n\(text)"
    do {
        let options = GenerationOptions(samplingMode: .greedy, maximumResponseTokens: 120)
        let response = try await session.respond(to: promptStr, options: options)
        let cleaned = response.content
            .trimmingCharacters(in: .whitespacesAndNewlines)
            .replacingOccurrences(of: "\n", with: " ")
        writeJSON(["ok": true, "available": true, "summary": cleaned])
    } catch {
        writeJSON(["ok": false, "available": true, "error": String(describing: error)], exitCode: 1)
    }
}

@main
struct BookmarksAI {
    static func main() async {
        let args = Array(CommandLine.arguments.dropFirst())
        let mode = args.first ?? "status"
        switch mode {
        case "status":
            let model = SystemLanguageModel.default
            let (avail, reason) = availabilityInfo(model)
            writeJSON([
                "ok": true,
                "available": avail,
                "reason": reason,
                "model": "Apple Intelligence (On-Device)",
                "on_device": [
                    "available": avail,
                    "reason": reason,
                    "model": "Apple Intelligence (On-Device)",
                ],
            ])
        case "route":
            await runRoute(readStdinJSON())
        case "extract":
            await runExtract(readStdinJSON())
        case "categorize":
            await runCategorize(readStdinJSON())
        case "diagram":
            await runDiagram(readStdinJSON())
        case "brief":
            await runBrief(readStdinJSON())
        default:
            writeJSON(["ok": false, "error": "Unknown mode: \(mode). Use status|route|extract|categorize|diagram|brief"], exitCode: 1)
        }
    }
}
