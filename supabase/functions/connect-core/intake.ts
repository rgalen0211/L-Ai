// "READ THE ROOM" (NEXT-CONNECT 153; Ryan 22:37): Ryagram's guidance for how a connected AI gets started with a person. A PURE function: no database, no network, nothing stored.
// The AI passes what the person has ALREADY told it; the answer is the ONE next step. Rules (Ryan):
//   1. First the basic question: what are you making? A data film, a compilation, or a department that is "coming soon" (said plainly).
//   2. Then the questions that fit the kind. A data film: the scale and the place, what to look at, the years, which picture. ONLY what the engine draws today is offered; the 3D interactive globe
//      (and a city or whole-country picture) is named as coming soon, never promised. A compilation: the Windows desktop app, folder NAMES, a phrase. (A song is not offered: song films are made elsewhere, never through this connection.)
//   3. NEVER ask what the person already said: a field that is known is never asked for again. The one exception is a "not drawn" answer (a globe, a city map): the person is asked to pick again, and the
//      answer says so (reask: true).
// Free text the AI passes (place, dataset, years) is never echoed back: the answer holds fixed sentences only.

export const KINDS = ["data_film", "compilation", "series_short", "department"] as const;
export const SCALES = ["city", "county", "state", "country", "world"] as const;
export const PICTURES = ["county_map", "state_map", "prism_map", "line", "bars", "paired", "globe"] as const;
export const CHOSE = ["phrase"] as const;
/** The series templates and card looks (the same words as set_series_short_request in tools.ts; tests pin the two lists together). */
export const SERIES = ["cooking", "history", "history-counter", "word-counter", "amv"] as const;
/** AUTOPILOT's own title looks (ryagram/local/title_cards.py THEMES): no more and no fewer. */
export const TITLE_LOOKS = ["sunny", "history", "cooking", "counter", "science", "plain"] as const;
export const LOOK_FOR = ["phrase", "signature"] as const;
/** What can unify a word counter's clips (AUTOPILOT 4b16d850): one year, one term, one campaign, one kind of event, one kind of event in one year, a date range of at most a year, a speed run (speedrun:60, a time limit: AUTOPILOT 9013ac48), or "open" (show what the library supports). */
export const CONTAINER_KINDS = ["year", "term", "campaign", "events", "events_year", "dates", "speedrun", "open"] as const;

export type Kind = (typeof KINDS)[number];
export type Scale = (typeof SCALES)[number];
export type Picture = (typeof PICTURES)[number];

export interface Known {
  kind?: Kind; scale?: Scale; place?: string; dataset?: string; years?: string; picture?: Picture;
  have_app?: boolean; folders_named?: boolean; chose?: string; department?: string;
  // a series Short or an AMV (CONNECT 12-13): every field is a choice, a yes or no, or a "given" flag: what the person typed is never passed here and never echoed
  template?: (typeof SERIES)[number]; topic_named?: boolean; speakers_named?: boolean; dates_chosen?: boolean; look_for?: (typeof LOOK_FOR)[number]; container_kind?: (typeof CONTAINER_KINDS)[number]; context_tail?: boolean;
  music_named?: boolean; cut_to_beat?: boolean; title_card?: boolean; title_look?: (typeof TITLE_LOOKS)[number]; hook_caption?: boolean; hook_named?: boolean;
}

export interface Step {
  step: string;                         // an id, for the AI and for tests
  asking: string | null;                // the one field this step asks about, or null when it asks nothing
  reask?: boolean;                      // true only when the field was known but cannot be drawn (the person is asked to pick again)
  ask: string | null;                   // the one question to put to the person, in plain words
  options: string[];                    // what to offer (only what exists today)
  say: string | null;                   // a plain statement to make to the person first (coming soon, not drawn)
  then: string;                         // what the AI does next (tool names), once the person has answered
  kind: Kind | null;                    // the kind as far as it is known (given or inferred)
  known: string[];                      // the fields this answer treats as already answered
}

const PICTURE_WORDS: Record<string, string> = {
  county_map: "a county map", state_map: "a state map", prism_map: "the living 3D prism map", line: "a line chart", bars: "a ranked bar race", paired: "a map and a bar race side by side", globe: "the 3D interactive globe",
};
const SCALE_PICTURES: Record<string, Picture[]> = {
  county: ["county_map", "prism_map", "line", "bars"],
  state: ["state_map", "prism_map", "line", "bars", "paired"],
};
const APP_OPTIONS = ["yes, I have it on Windows", "yes, I have it on a Mac", "no, I don't have it yet"];
const NOT_DRAWN_SCALE = "Ryagram draws state and county pictures today. A city picture and a whole-country or world picture are not drawn yet.";
const GLOBE = "The 3D interactive globe is coming soon. It is not available yet, so do not promise it.";
// Ryan walked a real ChatGPT chat on 11-20 (median age by state) and met the CATALOG-ONLY GAP: the subject was not one of the datasets Ryagram draws, and nothing told the AI what to say. These words are that answer.
// They are true whether or not the connector offers submit_prepared_data (Q634): they name it only as "if it is among your tools". tests/connect-catalog-gap.test.mjs pins them to the real catalog.
export const CATALOG_SAYS = "Ryagram draws only the datasets in the catalog that get_story_schema lists: today obesity and fast food by state, residential building permits by county, state unemployment, and the share of private-sector jobs in each industry by state.";
export const NO_MATCH = "If none of them fits the subject the person named, or the years they asked for, tell them so plainly and name the closest catalog subjects; never swap in a different dataset without saying so, never invent a dataset id, and do not build a film that is not the one they asked for. "
  + "If submit_prepared_data is among your tools, a table of their own subject can be handed over with it for them to look at and accept in the Ryagram app; if it is not, say that this subject cannot be made through this connection yet.";

export function inferKind(k: Known): Kind | null {
  if (k.kind) return k.kind;
  if (k.department !== undefined) return "department";
  if (k.template !== undefined || k.topic_named !== undefined || k.speakers_named !== undefined || k.dates_chosen !== undefined || k.look_for !== undefined || k.container_kind !== undefined || k.context_tail !== undefined || k.music_named !== undefined
    || k.cut_to_beat !== undefined || k.title_card !== undefined || k.title_look !== undefined || k.hook_caption !== undefined || k.hook_named !== undefined) return "series_short";
  if (k.chose !== undefined || k.folders_named !== undefined) return "compilation";
  if (k.scale !== undefined || k.place !== undefined || k.dataset !== undefined || k.years !== undefined || k.picture !== undefined) return "data_film";
  return null;
}

const present = (k: Known): string[] => (Object.entries(k) as [string, unknown][]).filter(([, v]) => v !== undefined && v !== null && v !== "").map(([f]) => f);

export function nextStep(input: Known): Step {
  const k: Known = {}; for (const [f, v] of Object.entries(input) as [keyof Known, unknown][]) if (v !== undefined && v !== null && v !== "") (k as Record<string, unknown>)[f] = v;
  const kind = inferKind(k);
  const known = present(k);
  const mk = (s: Omit<Step, "kind" | "known"> & Partial<Pick<Step, "kind" | "known">>): Step => ({ kind, known, ...s });

  // ---- 1. the basic question
  if (kind === null) {
    return mk({ step: "kind", asking: "kind", ask: "What would you like to make: a data film (numbers drawn as a map or a chart over time), a compilation of clips from your own videos, a series Short or a music video (AMV) from your own videos, or something else?",
      options: ["a data film", "a compilation of clips from my own videos", "a series Short or a music video (AMV) from my own videos", "something else (some departments are coming soon)"], say: null, then: "Pass the answer back as kind, then continue with suggest_next_step." });
  }

  // ---- a department that is not built
  if (kind === "department") {
    return mk({ step: "coming_soon", asking: null, ask: "Would you like to make a data film or a compilation of your own clips in the meantime?", options: ["a data film", "a compilation of clips from my own videos"],
      say: "That part of Ryagram is coming soon. It is not available yet, and nothing can be started in it today.", then: "If they choose, pass kind and continue with suggest_next_step. Do not invent a way to do the coming-soon thing." });
  }

  // ---- a compilation: the desktop app, folder names, a phrase
  if (kind === "compilation") {
    if (k.have_app === undefined) {
      return mk({ step: "app", asking: "have_app", ask: "A compilation is made on your own computer, from your own videos, by the Ryagram desktop app, on a Windows PC or a Mac. Do you have the app, on Windows or on a Mac?", options: APP_OPTIONS,
        say: null, then: "Pass have_app, then continue with suggest_next_step." });
    }
    if (k.have_app === false) {
      return mk({ step: "get_app", asking: null, ask: null, options: [], say: "The compilation is made in the Ryagram desktop app (Windows or Mac), on the person's own computer; their videos never leave it. The app is not open to everyone yet: if they do not already have it, tell them plainly that compilations are not available to them yet and offer a data film instead; if they will get it later, you can write down what they want so the app shows it when they open it.",
        then: "When they have the app, pass have_app: true and continue with suggest_next_step." });
    }
    if (k.folders_named === undefined) {
      return mk({ step: "folders", asking: "folders_named", ask: "Which folders of your videos should it look in? Tell me the folder NAMES as the app shows them (not where they are on your computer).", options: [],
        say: null, then: "Pass folders_named: true once you have the names, then continue with suggest_next_step." });
    }
    if (k.chose === undefined) {
      return mk({ step: "phrase", asking: "chose", ask: "Which phrase should it look for? It finds every time that phrase is said in your own videos.", options: ["a phrase: every time it is said"], say: null,
        then: "Pass chose as phrase once they have given you the phrase, then continue with suggest_next_step." });
    }
    if (k.chose !== "phrase") {
      // an old or mistaken answer (a song, or anything else) is not offered: say what is, ask again, never crash and never echo what was passed
      return mk({ step: "phrase_only", asking: "chose", reask: true, ask: "Which phrase should it look for?", options: ["a phrase: every time it is said"], say: "A compilation finds every time a phrase is said in the person's own videos. That is the only kind offered here; a song is not.",
        then: "Pass chose as phrase once they have given you the phrase, then continue with suggest_next_step." });
    }
    return mk({ step: "write_request", asking: null, ask: null, options: [], say: null,
      then: "Use set_compilation_request on their project (create_project first if there is none) with the phrase and the folder names. Tell them to open the Ryagram desktop app, where the request waits for them to check and build." });
  }

    // ---- a series Short or an AMV: the template, the desktop app (Windows or Mac), folder NAMES, then what that template needs, then the card choices. One question at a time.
  if (kind === "series_short") {
    const t = k.template;
    if (t === undefined) {
      return mk({ step: "series_template", asking: "template", ask: "Which would you like: a cooking Short, a history Short, a history counter (how many times something happened), a word counter (how often a politician says a phrase), or an AMV (a music video cut to the beat)?",
        options: ["cooking", "history", "history counter", "word counter", "AMV (a music video)"], say: null, then: "Pass template as cooking, history, history-counter, word-counter or amv, then continue with suggest_next_step." });
    }
    if (k.have_app === undefined) {
      return mk({ step: "app", asking: "have_app", ask: "This is made on your own computer, from your own videos, by the Ryagram desktop app, on a Windows PC or a Mac. Do you have the app, on Windows or on a Mac?", options: APP_OPTIONS,
        say: null, then: "Pass have_app, then continue with suggest_next_step." });
    }
    if (k.have_app === false) {
      return mk({ step: "get_app", asking: null, ask: null, options: [], say: "A series Short or an AMV is made in the Ryagram desktop app (Windows or Mac), on the person's own computer; their videos never leave it. The app is not open to everyone yet: if they do not already have it, tell them plainly that this is not available to them yet and offer a data film instead.",
        then: "When they have the app, pass have_app: true and continue with suggest_next_step." });
    }
    if (t === "amv") {
      if (k.music_named === undefined) {
        return mk({ step: "amv_music", asking: "music_named", ask: "Which folder holds the song? Tell me the folder NAME as the app shows it, and that the song is yours to use.", options: [], say: null, then: "Pass music_named: true once you have the folder name, then continue with suggest_next_step." });
      }
      if (k.folders_named === undefined) {
        return mk({ step: "folders", asking: "folders_named", ask: "Which folders of your videos should the clips come from? Tell me the folder NAMES as the app shows them (not where they are on your computer).", options: [], say: null, then: "Pass folders_named: true once you have the names, then continue with suggest_next_step." });
      }
      if (k.cut_to_beat === undefined) {
        return mk({ step: "amv_beat", asking: "cut_to_beat", ask: "Should the clips be cut to the beat of the song?", options: ["yes, cut to the beat", "no"], say: null, then: "Pass cut_to_beat as true or false, then continue with suggest_next_step." });
      }
      return mk({ step: "write_series_request", asking: null, ask: null, options: [], say: null,
        then: "Use set_series_short_request with template amv, the clip folder names and the music folder name (create_project first if there is none). Tell them to open the Ryagram desktop app, where the request waits for them to check and build; they confirm there that the song is theirs to use." });
    }
    if (t !== "word-counter" && k.folders_named === undefined) {
      return mk({ step: "folders", asking: "folders_named", ask: "Which folders of your videos or recipes should it use? Tell me the folder NAMES as the app shows them (not where they are on your computer).", options: [], say: null,
        then: "Pass folders_named: true once you have the names, then continue with suggest_next_step." });
    }
    if (t === "word-counter") {
      if (k.speakers_named === undefined) {
        return mk({ step: "wc_speakers", asking: "speakers_named", ask: "Which politician should it count? Name them as your library names their voice. You can add others, of any party, if you like.", options: [], say: "A word counter uses the person's own library, so no folders are asked. Never suggest a pairing or a party: the person picks who is counted.", then: "Pass speakers_named: true once you have the names, then continue with suggest_next_step." });
      }
      if (k.look_for === undefined) {
        return mk({ step: "wc_look_for", asking: "look_for", ask: "Which phrase should it count, or should Ryagram find the phrases this politician repeats most?", options: ["a phrase I name", "find signature phrases"], say: "Signature phrases are found for one politician at a time, and the person picks one in the app.", then: "Pass look_for as phrase or signature, then continue with suggest_next_step." });
      }
      if (k.container_kind === undefined) {
        const sig = k.look_for === "signature";
        return mk({ step: "wc_container", asking: "container_kind", ask: "What should the clips have in common? Pick ONE: a year, a term of office, a campaign, one kind of event, one kind of event in one year" + (sig ? "" : ", or a date range of at most one year") + ".",
          options: ["a year (for example 2017)", "a term of office (for example Trump's first term)", "a campaign (for example Trump 2020)", "one kind of event (for example all rallies)", "one kind of event in one year (for example rallies in 2020)", ...(sig ? [] : ["a date range of at most one year"]), "a speed run: as many as fit in under a minute, from all their footage (one politician)", "I'm not sure: show me what my library has"],
          say: "Every word counter Short has ONE container, so clips are never pooled from scattered events across years. NEVER guess or choose one for the person. Which containers work depends on what is in THEIR library, which only the Ryagram app can see: it lists the ones their library supports, with hit counts and seconds, whenever no container is named, and makes nothing until they pick. "
            + "So if they are unsure, pass container_kind open and save the request without a container; when they have picked, save it again with the container. A term or a campaign is for ONE politician (Obama, Trump or Biden). Event sets: state-of-the-union, weekly-address, rallies, troops, press-conferences, debates, inaugural. A speed run (speedrun:60) is a time limit instead: the fastest clean hits from ALL their footage, cut tight, that fit in under a minute; one politician, no dates, no context tail.",
          then: "Pass container_kind as year, term, campaign, events, events_year" + (sig ? "" : ", dates (a date range of at most one year)") + ", speedrun (a speed run: as many as fit in under a minute) or open (they want to see what their library supports), then continue with suggest_next_step." });
      }
      if (k.container_kind === "speedrun" && k.context_tail === true) {
        return mk({ step: "wc_context_tail_refused", asking: "context_tail", reask: true, ask: "A speed run is cut tight, so the context tail cannot go with it. Which would you like: the speed run, or the clips running on to the end of their sentences?", options: ["the speed run (cut tight)", "each clip runs on to the end of its sentence"],
          say: "A speed run is cut tight: leave the context tail off.", then: "Pass context_tail as false to keep the speed run, or pass container_kind as another container (year, term, campaign, events, events_year, dates or open) to keep the context tail, then continue with suggest_next_step." });
      }
      if (k.dates_chosen === undefined && k.container_kind !== "speedrun" && (k.container_kind === "dates" || (k.look_for === "signature" && k.container_kind !== "open"))) {
        return mk({ step: "wc_dates", asking: "dates_chosen", ask: k.container_kind === "dates" ? "Which two dates? Each a year, a month or a day, and at most one year apart." : "Should only some of their footage be read for the phrases? If so, which two dates (each a year, a month or a day), or all their footage?",
          options: k.container_kind === "dates" ? [] : ["between two dates", "all their footage"], say: null, then: "Pass dates_chosen: true once they have chosen (the dates, or all footage), then continue with suggest_next_step." });
      }
      if (k.context_tail === undefined && k.container_kind !== "speedrun") {
        return mk({ step: "wc_context_tail", asking: "context_tail", ask: "Should each clip run on to the end of its sentence (at most 6 seconds after the phrase), so the viewer hears what was said? It is off unless you say yes.", options: ["no, just the phrase", "yes, run on to the end of the sentence"],
          say: "SUGGEST yes only when the phrase is a generic one: every word a small word (a, the, of, we, will...) or one of make, sure, promise, promised, going, gonna, want, wanted, need, needed, let, tell, told, know, think, say, said, get, got, go, come, keep, give, take, do, done, ever, never, always, believe, hope, look (for example make sure, I promise, we will). The person decides; never turn it on for them. The clip never runs into another voice's turn.",
          then: "Pass context_tail as true or false, then continue with suggest_next_step." });
      }
    } else if (k.topic_named === undefined) {
      return mk({ step: "series_topic", asking: "topic_named", ask: "What is the Short about?", options: [], say: null, then: "Pass topic_named: true once they have told you the topic, then continue with suggest_next_step." });
    }
    if (k.title_card === undefined) {
      return mk({ step: "series_title_card", asking: "title_card", ask: "Do you want a title card at the start? A Short opens straight on its first picture or clip unless you say yes.", options: ["no title card", "yes, a title card"], say: null, then: "Pass title_card as true or false, then continue with suggest_next_step." });
    }
    if (k.title_card === true && t !== "word-counter" && k.title_look === undefined) {
      return mk({ step: "series_title_look", asking: "title_look", ask: "Which look should the title card have?", options: [...TITLE_LOOKS], say: "These are the only looks there are. Left alone, the Short uses its own look.", then: "Pass title_look as sunny, history, cooking, counter, science or plain, then continue with suggest_next_step." });
    }
    if (k.hook_caption === undefined) {
      return mk({ step: "series_hook_caption", asking: "hook_caption", ask: "Do you want the hook line shown as words over the first 2 seconds?", options: ["no hook caption", "yes, a hook caption"], say: null, then: "Pass hook_caption as true or false, then continue with suggest_next_step." });
    }
    if (k.hook_caption === true && t !== "word-counter" && k.hook_named === undefined) {
      return mk({ step: "series_hook", asking: "hook_named", ask: "What should the hook line say? One short line, at most 90 letters.", options: [], say: null, then: "Pass hook_named: true once they have given it, then continue with suggest_next_step." });
    }
    return mk({ step: "write_series_request", asking: null, ask: null, options: [], say: null,
      then: "Use set_series_short_request on their project (create_project first if there is none) with the template, the topic, the folder names and the choices they made" + (t === "word-counter" ? " (word_counter: the politician or politicians, the container if they chose one (leave it out if they were unsure: the app lists what their library supports; never guess one), date_from and date_to only for a date range of at most one year, or with signature to choose the footage read (never with a speed run, which reads all their footage); the phrase or signature; no topic and no folders; a custom hook must contain the container's words (for a speed run: under a minute); context_tail true only if they said yes, never with speedrun:60; add_narration only if they ask for a spoken line, which turns the title card on)" : "")
        + ". Tell them to open the Ryagram desktop app, where the request waits for them to check and build." + (t === "word-counter" ? " Every hit must be checked by a person in the app before the Short can be shared." : "") });
  }

  // ---- a data film
  if (k.scale === undefined) {
    return mk({ step: "scale", asking: "scale", ask: "What place do you want to look at, and at what scale: a city, a county, a state, a country, or the world?", options: [...SCALES].map((s) => s), say: null,
      then: "Pass scale (and place if they named one), then continue with suggest_next_step." });
  }
  if (k.scale !== "county" && k.scale !== "state") {
    return mk({ step: "scale_not_drawn", asking: "scale", reask: true, ask: "Would you like to look at it by state or by county instead?", options: ["by state", "by county"], say: NOT_DRAWN_SCALE,
      then: "Pass scale as state or county, then continue with suggest_next_step." });
  }
  if (k.place === undefined) {
    return mk({ step: "place", asking: "place", ask: k.scale === "county" ? "Which state or counties do you want to look at?" : "Which states do you want to look at, or all of them?", options: [], say: null,
      then: "Pass place, then continue with suggest_next_step." });
  }
  if (k.dataset === undefined) {
    return mk({ step: "dataset", asking: "dataset", ask: "What do you want to measure (for example building permits, unemployment, obesity, or the jobs in one industry)?", options: [], say: CATALOG_SAYS,
      then: `Use get_story_schema to see the catalog and pick the dataset that matches; pass dataset as a short name of the topic, then continue with suggest_next_step. ${NO_MATCH}` });
  }
  if (k.years === undefined) {
    return mk({ step: "years", asking: "years", ask: "Which years do you want to cover?", options: [], say: "Only the years the chosen dataset covers can be used; get_story_schema lists them.",
      then: "Pass years, then continue with suggest_next_step." });
  }
  const allowed = SCALE_PICTURES[k.scale];
  if (k.picture === undefined) {
    return mk({ step: "picture", asking: "picture", ask: "Which picture do you want?", options: allowed.map((p) => PICTURE_WORDS[p]), say: "A line chart works for every dataset; a map or a ranked bar race only for some (ask dataset_info for the dataset: it lists the views to use), so offer the line first and never promise a map or bars before you have looked. The 3D interactive globe is coming soon and is not offered yet.",
      then: "Pass picture as county_map, state_map, prism_map, line, bars or paired, then continue with suggest_next_step." });
  }
  if (k.picture === "globe") {
    return mk({ step: "picture_coming_soon", asking: "picture", reask: true, ask: "Which of these would you like instead?", options: allowed.map((p) => PICTURE_WORDS[p]), say: GLOBE,
      then: "Pass picture as one of the options, then continue with suggest_next_step." });
  }
  if (!allowed.includes(k.picture)) {
    return mk({ step: "picture_not_for_scale", asking: "picture", reask: true, ask: "Which of these would you like instead?", options: allowed.map((p) => PICTURE_WORDS[p]),
      say: `That picture does not fit a ${k.scale}-level film. These do.`, then: "Pass picture as one of the options, then continue with suggest_next_step." });
  }
  return mk({ step: "confirm_and_build", asking: null, ask: null, options: [], say: null,
    then: `Do NOT ask the person anything else they already told you. Call get_story_schema, choose the catalog dataset that matches the topic and the years it covers, and tell the person which one you chose. ${NO_MATCH} Then create_project, set_story (it checks every rule), and make_contact_sheet; show the result with get_film_link when it is ready.` });
}

export function stepText(s: Step): string {
  const lines: string[] = [];
  if (s.say) lines.push(s.say);
  if (s.ask) lines.push(`Ask the person (one question only): ${s.ask}`);
  if (s.options.length) lines.push("Offer: " + s.options.join("; ") + ".");
  lines.push(`Then: ${s.then}`);
  if (s.known.length) lines.push(`Already answered, do not ask again: ${s.known.join(", ")}.`);
  return lines.join("\n");
}
