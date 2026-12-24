// Ryagram library data (2A-2). Every call the app makes to Supabase lives
// here, so the views never build queries and every failure becomes one
// readable Error. The database enforces the rules; this layer just asks.
(() => {
  const ARTIFACT_BUCKET = 'ryagram-artifacts';
  const UPLOAD_BUCKET = 'ryagram-uploads';
  // Links to private files expire after 15 minutes; the page signs fresh ones each time it draws.
  const SIGNED_URL_SECONDS = 900;
  const JOB_COLUMNS = 'id, version_id, job_type, state, attempt, params, story_sha256, sheet_job_id, preview_job_id, engine_commit, '
    + 'run_on, cancel_requested, error_class, error_code, error_detail, progress, progress_note, created_at, started_at, ended_at';

  const LOOK_COLUMNS = 'id, name, title, based_on, spec, is_default, created_at, updated_at';

  // A single-row query that finds no row (a page that belongs to another account, or was removed) is a plain "not available", never the database's own sentence (live ride, Ryan 2026-10-26 17:32:
  // 'Cannot coerce the result to a single JSON object' after switching accounts). PostgREST says it two ways, by version, and always with code PGRST116.
  const NOT_AVAILABLE = 'This page isn’t available on this account.';
  const NO_ROW = /Cannot coerce the result to a single JSON object|JSON object requested, multiple \(or no\) rows returned/;
  const noRow = error => !!error && (error.code === 'PGRST116' || NO_ROW.test(String(error.message || '')));

  function ryagramData(client) {
    async function run(promise, fallback) {
      const { data, error } = await promise;
      if (error) {
        const err = new Error(noRow(error) ? NOT_AVAILABLE : (error.message || fallback));
        if (noRow(error)) err.notAvailable = true;                   // the page shows its own "not available" view for this
        throw err;
      }
      return data;
    }
    // An Edge Function that answers { url }: only Stripe's own pages (or the mock's in-app page) are followed.
    async function invokeUrl(name, body, fallback) {
      const { data, error } = await client.functions.invoke(name, { body });
      if (error) {
        let text = fallback;
        try { text = (await error.context.json()).error || text; } catch { /* keep the plain message */ }
        throw new Error(text);
      }
      const url = String(data?.url || '');
      if (!/^https:\/\/(checkout|billing)\.stripe\.com\//.test(url) && !/^#\/credits(\?|$)/.test(url)) throw new Error(fallback);
      return url;
    }

    let detailColumn = null;                          // unknown until the first jobs query
    const api = {
      async listProjects() {
        const projects = await run(
          client.from('projects').select('id, title, created_at, updated_at')
            .is('archived_at', null).order('updated_at', { ascending: false }),
          'Couldn’t load your projects.');
        if (!projects.length) return [];
        const versions = await run(
          client.from('versions').select('id, project_id, number, state')
            .in('project_id', projects.map(p => p.id)),
          'Couldn’t load your versions.');
        return projects.map(p => {
          const own = versions.filter(v => v.project_id === p.id).sort((a, b) => b.number - a.number);
          return { ...p, versionCount: own.length, latest: own[0] || null };
        });
      },

      // My films (NEXT-WEB 174): every live project with its newest version and that version's jobs, in three reads (projects, versions, jobs), never more than 50 films.
      async listFilms() {
        const projects = await run(client.from('projects').select('id, title, created_at, updated_at').is('archived_at', null).order('updated_at', { ascending: false }).limit(50), 'Couldn’t load your films.');
        if (!projects.length) return [];
        const versions = await run(client.from('versions').select('id, project_id, number, state').in('project_id', projects.map(p => p.id)), 'Couldn’t load your films.');
        const films = projects.map(p => ({ project: p, version: versions.filter(v => v.project_id === p.id).sort((a, b) => b.number - a.number)[0] || null, jobs: [] }));
        const ids = films.filter(f => f.version).map(f => f.version.id);
        if (ids.length) {
          const jobs = await run(client.from('jobs').select(JOB_COLUMNS).in('version_id', ids).order('created_at', { ascending: false }), 'Couldn’t load your films.');
          for (const f of films) if (f.version) f.jobs = jobs.filter(j => j.version_id === f.version.id);
        }
        return films;
      },

      // A project always starts with r1.
      async createProject(title) {
        const project = await run(
          client.from('projects').insert({ title: title.trim() }).select('id, title').single(),
          'Couldn’t create the project.');
        const r1 = await run(client.rpc('create_version', { p_project_id: project.id }),
          'The project was created, but r1 wasn’t.');
        return { project, version: r1 };
      },

      renameProject(id, title) {
        return run(client.from('projects').update({ title: title.trim() }).eq('id', id).select('id, title').single(),
          'Couldn’t rename the project.');
      },

      // Has this account EVER had a project, archived ones included (the owner reads its own archived rows)? The new builder's sample film is made only for an account that never had one,
      // so a person who deleted the sample never gets it back.
      async everHadProject() {
        const rows = await run(client.from('projects').select('id').limit(1), 'Couldn\u2019t load your projects.');
        return rows.length > 0;
      },

      archiveProject(id) {
        return run(client.from('projects').update({ archived_at: new Date().toISOString() }).eq('id', id)
          .select('id').single(), 'Couldn’t archive the project.');
      },

      async getProject(id) {
        const project = await run(
          client.from('projects').select('id, title, created_at, updated_at, archived_at').eq('id', id).single(),
          'Project not found.');
        const versions = await run(
          client.from('versions')
            .select('id, number, state, parent_version_id, restorability, created_at, updated_at')
            .eq('project_id', id).order('number', { ascending: true }),
          'Couldn’t load the versions.');
        return { project, versions };
      },

      // r(n+1), copied from fromVersionId when given.
      createVersion(projectId, fromVersionId) {
        const args = { p_project_id: projectId };
        if (fromVersionId) args.p_from_version_id = fromVersionId;
        return run(client.rpc('create_version', args), 'Couldn’t create the version.');
      },

      // The home page's film cards: ONLY the picture rows of one version (a thumbnail or a contact sheet), newest first: one read, not the version page's project, parent, files and jobs (WEB 11-20, CC1's review).
      artifactsFor(versionId) {
        return run(client.from('artifacts').select('id, kind, storage_path, created_at').eq('version_id', versionId).in('kind', ['thumbnail', 'contact_sheet'])
          .is('deleted_at', null).order('created_at', { ascending: false }), 'Couldn’t load the picture.');
      },

      async getVersion(id) {
        const version = await run(
          client.from('versions')
            .select('id, project_id, number, state, parent_version_id, story_spec, story_sha256, dataset_id, restorability, note, created_at, updated_at')
            .eq('id', id).single(),
          'Version not found.');
        const [project, parent, artifacts, jobs] = await Promise.all([
          run(client.from('projects').select('id, title').eq('id', version.project_id).single(), 'Project not found.'),
          version.parent_version_id
            ? run(client.from('versions').select('id, number').eq('id', version.parent_version_id).single(), 'Parent not found.')
                .catch(() => null)
            : null,
          run(client.from('artifacts').select('id, job_id, kind, storage_path, mime, bytes, duration_s, width, height, created_at')
                .eq('version_id', id).is('deleted_at', null).order('created_at', { ascending: false }),
              'Couldn’t load the files.'),
          api.listJobs(id)
        ]);
        // The database already hides files of jobs that didn't complete (partial uploads);
        // filtering here too keeps the page right against older data or the mock.
        const complete = new Set(jobs.filter(j => j.state === 'complete').map(j => j.id));
        return { version, project, parent, artifacts: artifacts.filter(a => complete.has(a.job_id)), jobs };
      },

      saveStory(id, story) {
        // The worker's title-card limits, checked HERE, before anything is sent (assets/app-limits.js): a story that would fail the render is
        // refused with a plain sentence at save time. Every save in the app goes through this function.
        const problems = window.ryagramLimits ? window.ryagramLimits.titleProblems(story) : [];
        if (problems.length) return Promise.reject(new Error(problems.join(' ')));
        return run(client.from('versions').update({ story_spec: story }).eq('id', id)
          .select('id, story_sha256, updated_at').single(), 'Couldn’t save the story.');
      },

      setVersionState(id, state) {
        return run(client.from('versions').update({ state }).eq('id', id).select('id, state').single(),
          'Couldn’t change the version.');
      },

      // progress_detail arrives with SQL 20261003000100; until then the jobs load without it.
      async listJobs(versionId) {
        const query = cols => client.from('jobs').select(cols).eq('version_id', versionId).order('created_at', { ascending: false });
        if (detailColumn !== false) {
          const { data, error } = await query(`${JOB_COLUMNS}, progress_detail`);
          if (!error) { detailColumn = true; return data; }
          if (!/progress_detail/.test(error.message || '')) throw new Error(error.message || 'Couldn’t load the jobs.');
          detailColumn = false;
        }
        return run(query(JOB_COLUMNS), 'Couldn’t load the jobs.');
      },

      // The database checks everything again: parameters, the ladder, the kill switch.
      submitJob(versionId, jobType, params, ladder) {
        return run(client.rpc('submit_job', {
          p_version_id: versionId, p_job_type: jobType, p_params: params || {},
          p_sheet_job_id: ladder?.sheetJobId ?? null, p_preview_job_id: ladder?.previewJobId ?? null
        }), 'Couldn’t submit the job.');
      },

      cancelJob(jobId) {
        return run(client.rpc('cancel_job', { p_job_id: jobId }), 'Couldn’t cancel the job.');
      },

      // The engine version the render worker runs now, or null when unknown (no job has run
      // yet, or the database predates current_engine_commit). Never an error for the page.
      async currentEngine() {
        try {
          const { data, error } = await client.rpc('current_engine_commit');
          return error ? null : data || null;
        } catch { return null; }
      },

      queuePosition(jobId) {
        return run(client.rpc('queue_position', { p_job_id: jobId }), 'Couldn’t read the queue.');
      },

      // Calls onChange whenever one of this version's jobs changes. live() is
      // false until Realtime confirms the subscription, so the caller polls.
      watchJobs(versionId, onChange) {
        let live = false;
        if (typeof client.channel !== 'function') return { live: () => false, stop() {} };
        const channel = client.channel(`jobs:${versionId}`)
          .on('postgres_changes', { event: '*', schema: 'public', table: 'jobs', filter: `version_id=eq.${versionId}` },
              () => onChange())
          .subscribe(status => { live = status === 'SUBSCRIBED'; });
        return { live: () => live, stop: () => { live = false; client.removeChannel(channel); } };
      },

      // Credits (2B ledger). All derived by the database; nothing here stores a balance.
      creditBalances() {
        return run(client.from('credit_balances').select('pool, available, held'), 'Couldn’t load your credits.');
      },
      async creditQuote(versionId, jobType) {
        const rows = await run(client.rpc('credit_quote', { p_version_id: versionId, p_job_type: jobType }), 'Couldn’t price this.');
        return Array.isArray(rows) ? rows[0] || null : rows;
      },
      async jobAccounting(versionId) {
        const rows = await run(client.from('job_accounting')
          .select('job_id, price_code, credits_quoted, free_preview, held, captured, released, refunded')
          .eq('version_id', versionId), 'Couldn’t load job credits.');
        return Object.fromEntries(rows.map(r => [r.job_id, r]));
      },

      // Packs and plans on sale: the current price version's codes that stripe_prices sells.
      async shopOffers() {
        const [prices, onSale] = await Promise.all([
          run(client.from('credit_prices').select('price_version, code, credits, price_cents, monthly, effective_from'), 'Couldn’t load prices.'),
          run(client.from('stripe_prices').select('price_code, mode, active'), 'Couldn’t load prices.')]);
        const now = new Date().toISOString();
        const inEffect = prices.filter(p => p.effective_from <= now);
        const current = inEffect.reduce((a, p) => (!a || p.effective_from > a.effective_from ? p : a), null)?.price_version;
        const sale = new Set(onSale.filter(s => s.active).map(s => s.price_code));
        return inEffect.filter(p => p.price_version === current && sale.has(p.code) && p.price_cents != null)
          .sort((a, b) => a.price_cents - b.price_cents);
      },
      // What a full film costs, from the same price table the ledger charges from (credit_prices: final_line / final_map / final_paired, current price version). Signed-in people can read it.
      async filmPrices() {
        const prices = await run(client.from('credit_prices').select('price_version, code, credits, effective_from'), 'Couldn’t load prices.');
        const now = new Date().toISOString();
        const inEffect = prices.filter(p => p.effective_from <= now);
        const current = inEffect.reduce((a, p) => (!a || p.effective_from > a.effective_from ? p : a), null)?.price_version;
        return inEffect.filter(p => p.price_version === current && /^final_(line|map|paired)$/.test(p.code));
      },
      async myPlan() {
        const rows = await run(client.from('stripe_subscriptions')
          .select('subscription_id, price_code, status, current_period_end, cancel_at_period_end'), 'Couldn’t load your plan.');
        const order = ['active', 'trialing', 'past_due', 'unpaid', 'incomplete'];
        return rows.filter(r => order.includes(r.status)).sort((a, b) => order.indexOf(a.status) - order.indexOf(b.status))[0] || null;
      },
      // Both return a Stripe URL to go to; card details are entered only on Stripe's pages.
      startCheckout(priceCode) { return invokeUrl('stripe-checkout', { price_code: priceCode }, 'Couldn’t start the checkout.'); },
      openBillingPortal() { return invokeUrl('stripe-checkout', { action: 'portal' }, 'Couldn’t open plan settings.'); },
      // The Windows app's invite-only download (CONNECT's app-download function, 2026-10-26): asks for a short-lived link for THIS signed-in account. Returns the answer's body as the function gave it
      // (the card checks it before following anything) or throws an Error carrying the HTTP status, so the card can say a plain sentence for each refusal. Fixed function name: the page never posts to an address it was handed.
      async requestAppDownload() {
        const { data, error } = await client.functions.invoke('app-download', { body: {} });
        if (error) {
          const e = new Error('Couldn’t get the download link.');
          e.status = Number(error.context && error.context.status) || 0;
          try { const j = await error.context.json(); if (j && typeof j.error === 'string') e.serverWords = j.error.replace(/[\u0000-\u001f\u007f]/g, ' ').trim().slice(0, 300); } catch { /* the page's own sentence for this status is used */ }
          throw e;
        }
        return data;
      },

      // Account (queue item 7). The password is Supabase Auth's; the rest is the database's.
      async changePassword(password) {
        const { error } = await client.auth.updateUser({ password });
        if (error) throw new Error(error.message || 'Couldn’t change the password.');
      },
      // One-time notes a person has closed (the new builder's tour, Ryan 12-14), kept on the ACCOUNT, not the browser: Auth's own user_metadata, which the person may write.
      // A preference only: nothing is allowed or refused by it. A failed read says "not seen" (the note shows once more); a failed write is thrown for the page to ignore.
      async noteSeen(key) {
        try { const { data } = await client.auth.getSession(); const m = data && data.session && data.session.user && data.session.user.user_metadata; return !!(m && m.ryagram_seen && m.ryagram_seen[key]); } catch { return false; }
      },
      async markNoteSeen(key) {
        const { data } = await client.auth.getSession();
        const m = (data && data.session && data.session.user && data.session.user.user_metadata) || {};
        const { error } = await client.auth.updateUser({ data: { ryagram_seen: { ...(m.ryagram_seen || {}), [key]: new Date().toISOString().slice(0, 10) } } });
        if (error) throw new Error(error.message || 'Couldn\u2019t save that.');
      },
      // Supabase Auth sends a confirmation link to the NEW address; the address changes only when it is pressed.
      async changeEmail(email) {
        const { error } = await client.auth.updateUser({ email });
        if (error) throw new Error(error.message || 'Couldn’t start the email change.');
      },
      // Everything the person can read as themselves (row-level security returns only their own rows). A table that can't be read becomes { error } so the file says so.
      async collectMyData() {
        const read = async (table, columns, order) => {
          try {
            let q = client.from(table).select(columns);
            if (order) q = q.order(order, { ascending: true });
            const { data, error } = await q;
            if (error) return { error: error.message || 'not readable' };
            return data || [];
          } catch (err) { return { error: String(err?.message || err) }; }
        };
        const names = {
          projects: ['projects', '*', 'created_at'],
          versions: ['versions', '*', 'created_at'],
          jobs: ['jobs', JOB_COLUMNS, 'created_at'],
          film_requests: ['film_requests', 'id, created_at, question, notes, credits, status, admin_note, delivered_url', 'id'],
          render_orders: ['render_orders', 'id, state, want, error_code, created_at, ended_at, version_id', 'created_at'],
          credit_balances: ['credit_balances', '*'],
          credit_ledger: ['credit_ledger', '*', 'created_at'],
          account_settings: ['account_settings', '*']
        };
        const out = {};
        for (const [key, [table, columns, order]] of Object.entries(names)) out[key] = await read(table, columns, order);
        return out;
      },
      async uploadRetention() {
        const rows = await run(client.from('account_settings').select('upload_retention'), 'Couldn’t load your settings.');
        return rows[0]?.upload_retention || 'keep';
      },
      setUploadRetention(value) {
        return run(client.from('account_settings').upsert({ upload_retention: value }, { onConflict: 'owner_id' }).select('upload_retention'),
                   'Couldn’t save your choice.');
      },
      async deleteAccount(confirmEmail) {
        const { data, error } = await client.functions.invoke('delete-account', { body: { confirm_email: confirmEmail } });
        if (error) {
          let text = 'Couldn’t delete the account just now.';
          try { text = (await error.context.json()).error || text; } catch { /* keep the plain message */ }
          throw new Error(text);
        }
        return data;
      },
      signOut() { window.ryagramSwitches?.forget(); return client.auth.signOut(); },

      // What a film is made from (SQL 20261004000100): the database makes the version's sources match its story
      // and fills each card's facts from its internal catalog. Null when that SQL isn't applied yet.
      async syncSources(versionId) {
        const { data, error } = await client.rpc('sync_version_sources', { p_version: versionId });
        if (error) {
          if (/does not exist|schema cache|PGRST202|Could not find the function/i.test(`${error.message || ''} ${error.code || ''}`)) return null;
          throw new Error(error.message || 'Couldn\u2019t load the sources.');
        }
        return data || [];
      },

      // The sources already recorded (what a refused sync left in place).
      async listSources(versionId) {
        const rows = await run(client.from('version_sources')
          .select('dataset_ref, kind, title, publisher, source_url, coverage, licence_short, licence_full, position')
          .eq('version_id', versionId).order('position', { ascending: true }), 'Couldn’t load the sources.');
        return rows || [];
      },

      // Upload your own data (SQL 20261004000200/300): a spreadsheet goes to the person's own private slot, the worker reads
      // it and reports what it found, the person confirms what the columns mean, then it can be a film's data.
      // Null when that SQL isn't applied yet.
      // Download my data (NEXT-WEB 153): everything the person may take, read with THEIR OWN session: the dataset row (their own, by the owner policy), the fetch receipt if it was fetched,
      // the file as received from their private slot, and the cleaned table if one has been written next to it (clean.csv; the worker does not write one yet). A missing file is not an error: the receipt still stands.
      async downloadParts(datasetId) {
        if (typeof datasetId !== 'string' || !/^[0-9a-f-]{36}$/i.test(datasetId)) throw new Error('That dataset was not found.');
        const { data: dataset, error } = await client.from('datasets').select('id, name, filename_label, ext, bytes, sha256, status, retention, trust_label, trust_ack_at, mapping, ingest_report, uploaded_at, created_at, origin, licence_class, storage_path').eq('id', datasetId).maybeSingle();
        if (error) throw new Error('Couldn\u2019t read your data. Try again.');
        if (!dataset) throw new Error('That dataset was not found.');
        let fetchRow = null;
        if (dataset.origin === 'fetched') {
          const r = await client.from('dataset_fetches').select('final_url, host, publisher, retrieved_at, licence_text, licence_class, licence_source, sha256').eq('dataset_id', datasetId).maybeSingle();
          fetchRow = r && r.data ? r.data : null;
        }
        const grab = async path => { try { const r = await client.storage.from(UPLOAD_BUCKET).download(path); return r && !r.error && r.data ? r.data : null; } catch (e) { return null; } };
        const file = dataset.storage_path ? await grab(dataset.storage_path) : null;
        const clean = dataset.storage_path ? await grab(dataset.storage_path.replace(/[^/]+$/, 'clean.csv')) : null;
        return { dataset, fetchRow, file, clean };
      },
      async listUploads() {
        const { data, error } = await client.from('datasets')
          .select('id, name, filename_label, ext, bytes, status, retention, geography, mapping, ingest_report, uploaded_at, delete_requested_at, created_at')
          .eq('source', 'upload').is('deleted_at', null).is('delete_requested_at', null).order('created_at', { ascending: false });
        if (error) {
          if (/column|does not exist|schema cache/i.test(error.message || '')) return null;
          throw new Error(error.message || 'Couldn’t load your data.');
        }
        const ingests = await run(client.from('dataset_ingests').select('dataset_id, state, error_code, error_detail'), 'Couldn’t load your data.');
        const byId = new Map((ingests || []).map(i => [i.dataset_id, i]));
        return (data || []).map(d => ({ ...d, ingest: byId.get(d.id) || null }));
      },
      // Three steps, in order: open a slot (the database checks type, size and quota), put the file in it, say it's there.
      // If the file never arrives the slot is deleted so nothing is left half-made.
      async startUpload(file, { label, ext, contentType, retention }) {
        const rows = await run(client.rpc('create_upload', { p_label: label, p_ext: ext, p_bytes: file.size, p_retention: retention || null }),
          'Couldn’t start the upload.');
        const slot = Array.isArray(rows) ? rows[0] : rows;
        const { error } = await client.storage.from(UPLOAD_BUCKET).upload(slot.storage_path, file, { contentType, upsert: false });
        if (error) {
          await client.rpc('request_dataset_deletion', { p_dataset: slot.dataset_id });
          throw new Error('The file didn’t upload. Check your connection and try again.');
        }
        await run(client.rpc('finish_upload', { p_dataset: slot.dataset_id }), 'Couldn’t finish the upload.');
        return slot.dataset_id;
      },
      // S5 (proposed SQL set_dataset_provenance; see the MAILBOX post): who published the data, the licence or permission, the unit and the attestation. Refuses until that SQL exists.
      setUploadProvenance(datasetId, p) {
        return run(client.rpc('set_dataset_provenance', { p_dataset: datasetId, p_publisher: p.publisher, p_link: p.link || null, p_licence: p.licence, p_licence_note: p.licence_note || null, p_unit: p.unit, p_decimals: p.decimals, p_attested: p.attested === true }),
          'Couldn\u2019t save where this data comes from.');
      },
      // The third argument is the person's tick on 'I understand, use it anyway.' (RULINGS 2026-10-26, Q234). The database REFUSES without it (CONNECT's trust-label migration), so an older page that
      // does not send it fails safe instead of approving an upload nobody saw labelled. Anything but a real true is sent as false.
      confirmMapping(datasetId, mapping, trustAck) {
        return run(client.rpc('confirm_dataset_mapping', { p_dataset: datasetId, p_mapping: mapping, p_trust_ack: trustAck === true }), 'Couldn’t save that.');
      },
      attachUpload(versionId, datasetId) {
        return run(client.rpc('attach_upload_to_version', { p_version: versionId, p_dataset: datasetId }), 'Couldn’t use this data.');
      },
      deleteUpload(datasetId) {
        return run(client.rpc('request_dataset_deletion', { p_dataset: datasetId }), 'Couldn’t delete this data.');
      },

      // Ryan's admin view: is this account an admin (false if the SQL isn't applied), and the
      // waitlist COUNTS per film link per day (the function refuses everyone else).
      async isAppAdmin() {
        const { data, error } = await client.rpc('is_app_admin');
        return !error && data === true;
      },
      // Option B (CONNECT's contract, NEXT-WEB waiting pages): who am I (active or waiting), use an invite code on a waiting account, and Ryan's list with an approve button.
      // The person's OWN per-account switch list (Q576): the server returns only the names an admin turned on for this account; an error is thrown and the page treats it as an empty list.
      async mySwitches() {
        const { data, error } = await client.rpc('my_switches');
        if (error) throw new Error('Couldn’t read your switches.');
        return data;
      },
      async myAccess() {
        const { data, error } = await client.rpc('my_access');
        if (error) throw new Error('Couldn’t check your access.');
        return data;
      },
      async claimInvite(code) {
        const { data, error } = await client.functions.invoke('claim-invite', { body: { code } });
        if (error) { let text = 'Couldn’t check the code just now. Try again in a minute.'; try { text = (await error.context.json()).error || text; } catch { /* keep the plain message */ } throw new Error(text); }
        return data;
      },
      adminWaitingList() {
        return run(client.rpc('admin_waiting_list'), 'Couldn’t load the waiting list.');
      },
      // Approve goes through CONNECT's approve-waiting function (it opens the account, pays the welcome credits once and sends the access-opens email), never the bare database call.
      async adminApproveWaiting(userId, reason) {
        const { data, error } = await client.functions.invoke('approve-waiting', { body: { user_id: userId, reason } });
        if (error) { let text = 'Couldn’t approve that account.'; try { text = (await error.context.json()).error || text; } catch { /* keep the plain message */ } throw new Error(text); }
        return data;
      },
      // "Create an account" (Q378 A, Ryan 11-04 15:47): CONNECT's join function, email only; the person chooses a password from the emailed link. {ok, off, message}: off = not open yet (409).
      // The 18+ box (Ryan 11-21): CONNECT's join wants { email, adult_confirmed: true }. Sent ONLY for a ticked box; anything else sends nothing. (The older join ignores the extra field.)
      async joinWaiting(email, over18) {
        if (over18 !== true) return { ok: false, off: false, message: 'Tick the box to say you are 18 or older.' };
        const { data, error } = await client.functions.invoke('join', { body: { email: String(email || '').trim(), adult_confirmed: true } });
        if (!error) return { ok: true, off: false, message: data && data.message };
        let text = 'Couldn’t send that just now. Try again in a minute.', status = 0;
        try { status = error.context.status || 0; text = (await error.context.json()).error || text; } catch { /* keep the plain message */ }
        // The page's own words for the two answers whose server text is wrong or unsafe to show: 409 (not open: the server once said "Join the waitlist instead", which is not a thing any more) and 503 (the email did not go out).
        if (status === 409) text = 'Making an account is not open yet. Please try again later.';
        else if (status === 503) text = 'We could not send the email just now. Please try again in a few minutes.';
        return { ok: false, off: status === 409, message: text };
      },
      waitlistByFilm(days) {
        return run(client.rpc('waitlist_by_film', { p_days: days }), 'Couldn\u2019t load the waitlist counts.');
      },
      // Visits to /ryagram/ (a cookieless tally, SQL 20261006000100) next to signups, by day and by link source. Admin only.
      visitsByDay(days) {
        return run(client.rpc('visits_by_day', { p_days: days }), 'Couldn\u2019t load the visit counts.');
      },
      visitsBySource(days) {
        return run(client.rpc('visits_by_source', { p_days: days }), 'Couldn\u2019t load the visit counts.');
      },

      // Operations (SQL 20261010000100): is rendering alive? Never throws: no answer means no notice.
      async serviceStatus() {
        try {
          const { data, error } = await client.rpc('service_status');
          return error ? null : data;
        } catch { return null; }
      },
      // The help form. job is the person's own job id (the server attaches its state and error code, never its content);
      // website is the hidden honeypot field and must stay empty.
      async submitSupport({ email, topic, message, job, website }) {
        return run(client.rpc('submit_support', { p_email: email, p_topic: topic, p_message: message, p_job: job || null, p_website: website || '' }),
          'Couldn\u2019t send that just now. Please try again, or write to hello@ryagram.com.');
      },

      // Ryan's Operations screen (SQL 20261010000100): one summary, and the three buttons. Admin only; the functions refuse everyone else.
      // The approval queue for full renders (PIPE-1): admin only (the database refuses everyone else). Decide = approve (starts the render) or decline (returns the credits).
      adminRenderQueue() { return run(client.rpc('admin_render_queue'), 'Couldn\u2019t load the render requests.'); },
      adminRenderDecide(stage, approve, note) { return run(client.rpc('admin_render_decide', { p_stage: stage, p_approve: approve === true, p_note: note ? String(note).slice(0, 500) : null }), 'Couldn\u2019t record that decision.'); },
      adminOps() { return run(client.rpc('admin_ops'), 'Couldn\u2019t load operations.'); },
      // Community reports and copyright (BUILDER 12-21, Ryan's Community option 1; SQL 20261206000300 and 000600). Admin only: the server checks (require_admin).
      adminCommunityReports(status, limit) { return run(client.rpc('admin_community_reports_list', { p_status: status === 'all' ? null : status, p_limit: limit || 100 }), 'Couldn\u2019t load the Community reports.'); },
      adminCommunityDecide(kind, id, decision) { return run(client.rpc('admin_community_item_decide', { p_item_kind: kind, p_item_id: id, p_decision: decision }), 'Couldn\u2019t record that decision.'); },
      adminCopyrightHold(c) { return run(client.rpc('admin_community_copyright_hold', { p_item_kind: c.kind, p_item_id: c.id, p_notice_on: c.noticeOn, p_notice_complete: c.complete, p_report_id: c.reportId ?? null, p_owner_id: c.ownerId || null, p_why: c.why || null }), 'Couldn\u2019t hold that item.'); },
      adminCopyrightRecord(caseId, what, on, why) { return run(client.rpc('admin_community_copyright_record', { p_case_id: caseId, p_what: what, p_on: on || null, p_why: why || null }), 'Couldn\u2019t record that.'); },
      adminCopyrightRestore(caseId, why) { return run(client.rpc('admin_community_copyright_restore', { p_case_id: caseId, p_why: why || null }), 'Couldn\u2019t restore that item.'); },
      adminCopyrightTakeDown(caseId, why) { return run(client.rpc('admin_community_copyright_take_down', { p_case_id: caseId, p_why: why || null }), 'Couldn\u2019t take that item down.'); },
      adminCopyrightDue() { return run(client.rpc('admin_community_copyright_due'), 'Couldn\u2019t load the copyright cases.'); },
      adminCopyrightOwners() { return run(client.rpc('admin_community_copyright_owners'), 'Couldn\u2019t load the owner counts.'); },
      // Community version 1 posts (BUILDER 12-21; migration 20261221000100, NOT APPLIED). The server decides every refusal; run() passes its sentence on as is.
      adminCommunityPosts(status, limit) { return run(client.rpc('admin_community_posts', { p_status: !status || status === 'all' ? null : status, p_limit: limit || 200 }), 'Couldn\u2019t load the Community posts.'); },
      adminCommunityPostSet(id, status, why) { return run(client.rpc('admin_community_post_set', { p_id: id, p_status: status, p_why: why || null }), 'Couldn\u2019t change that post.'); },
      adminCommunityPostingSet(open) { return run(client.rpc('admin_community_posting_set', { p_open: open === true }), 'Couldn\u2019t change the posting switch.'); },
      adminCommunityBlockedName(name, add) { return run(client.rpc('admin_community_blocked_name', { p_name: name, p_add: add === true }), 'Couldn\u2019t change the blocked names.'); },
      // our own copy of a video's YouTube picture, made once on the server (functions/community-thumb)
      async communityThumb(youtubeId) {
        const { data, error } = await client.functions.invoke('community-thumb', { body: { youtube_id: youtubeId } });
        if (error || !data || data.stored !== true) throw new Error('The picture could not be stored.');
      },
      adminCommunitySeed(items) { return run(client.rpc('admin_community_seed', { p_items: items }), 'Couldn\u2019t add those posts.'); },
      myCommunityPosts() { return run(client.rpc('my_community_posts'), 'Couldn\u2019t load your Community posts.'); },
      myCommunityPostFilm(versionId, title, summary) { return run(client.rpc('my_community_post_film', { p_version: versionId, p_title: title || null, p_summary: summary || null }), 'Couldn\u2019t post this film to Community.'); },
      adminWorkerHealth() { return run(client.rpc('admin_worker_health'), 'Couldn\u2019t load the worker\u2019s health.'); },
      // Auto-render switch and per-person daily caps (PIPE-1, SQL 20261017000600). Admin only; the database refuses everyone else.
      async adminAutoRender() { const ops = await run(client.rpc('admin_ops'), 'Couldn\u2019t load the auto-render setting.'); return { on: ops?.orders?.auto_render === true, defaultCap: ops?.orders?.default_credits_per_day ?? null }; },
      adminSetAutoRender(on) { return run(client.rpc('admin_set_auto_render', { p_on: on === true }), 'Couldn\u2019t change auto-render.'); },
      adminUserCaps() { return run(client.rpc('admin_user_caps'), 'Couldn\u2019t load the caps.'); },
      adminSetUserCap(owner, perDay) { return run(client.rpc('admin_set_user_cap', { p_owner: owner, p_credits_per_day: perDay }), 'Couldn\u2019t save that cap.'); },
      adminAnswerSupport(id) { return run(client.rpc('admin_answer_support', { p_id: id }), 'Couldn\u2019t update that.'); },
      adminAckStripe(id) { return run(client.rpc('admin_ack_stripe', { p_event_id: id }), 'Couldn’t update that payment event.'); },
      // Creator beta applications (SQL 20261014000100): Ryan's list, and Approve / Decline. Neither sends anything or moves credits.
      adminCreatorBeta() { return run(client.rpc('admin_creator_beta'), 'Couldn\u2019t load creator applications.'); },
      adminDecideCreator(id, decision) { return run(client.rpc('admin_decide_creator', { p_id: id, p_decision: decision }), 'Couldn\u2019t update that application.'); },
      // Creator beta flow (SQL 20261016000200): a signed-in person asks for a film; Ryan makes invites and moves requests along. Each is one RPC.
      filmRequestCost() { return run(client.rpc('film_request_cost'), 'Couldn\u2019t load the price.'); },
      requestFilm(question, notes) { return run(client.rpc('request_film', { p_question: question, p_notes: notes || '' }), 'Couldn\u2019t send that request.'); },
      myFilmRequests() { return run(client.from('film_requests').select('id, created_at, question, notes, credits, status, admin_note, delivered_url').order('id', { ascending: false }).limit(30), 'Couldn\u2019t load your film requests.'); },
      adminFilmRequests() { return run(client.rpc('admin_film_requests'), 'Couldn\u2019t load film requests.'); },
      adminFilmRequestSet(id, status, note, url) { return run(client.rpc('admin_film_request_set', { p_id: id, p_status: status, p_note: note || '', p_url: url || null }), 'Couldn\u2019t update that request.'); },
      adminCreatorInvite(id, credits) { return run(client.rpc('admin_creator_invite', { p_id: id, p_credits: credits == null ? null : credits }), 'Couldn\u2019t make that invite.'); },
      // Engine profiles, "Your look" (SQL 20261017000300). A person reads and deletes only their own rows; every write goes through set_engine_profile(), which refuses any key the
      // profile schema does not have. The server's answer is the one that counts.
      listLooks() { return run(client.from('engine_profiles').select(LOOK_COLUMNS).order('name', { ascending: true }), 'Couldn\u2019t load your looks.'); },
      async getLook(name) {
        const rows = await run(client.from('engine_profiles').select(LOOK_COLUMNS).eq('name', name), 'Couldn\u2019t load that look.');
        return rows[0] || null;
      },
      async defaultLook() {
        const rows = await run(client.from('engine_profiles').select(LOOK_COLUMNS).eq('is_default', true), 'Couldn\u2019t load your default look.');
        return rows[0] || null;
      },
      saveLook(spec, makeDefault) { return run(client.rpc('set_engine_profile', { p_spec: spec, p_make_default: makeDefault === true }), 'Couldn\u2019t save that look.'); },
      deleteLook(id) { return run(client.from('engine_profiles').delete().eq('id', id).select('id'), 'Couldn\u2019t delete that look.'); },
      // A free contact sheet of a look on the engine's sample story, in the person's own "Profile preview (sample)" project (never a render that costs credits).
      async lookSheet(story, periods) {
        const TITLE = 'Profile preview (sample)';
        const projects = await api.listProjects();
        // Only OUR sample project is reused and overwritten: its latest story carries the sample story's name. A person's own project that happens to share the title is never touched.
        let project = null, version = null;
        for (const cand of projects.filter(p => p.title === TITLE && !p.archived_at)) {
          const all = (await api.getProject(cand.id)).versions;
          const last = all[all.length - 1];
          if (last && last.story_spec && last.story_spec.name === story.name) {
            project = cand;
            version = window.ryagramJobs.versionTakesJobs(last.state) ? last : await api.createVersion(cand.id, null);
            break;
          }
        }
        if (!project) {
          const made = await api.createProject(TITLE);
          project = made.project; version = made.version;
        }
        await api.saveStory(version.id, story);
        await api.submitJob(version.id, 'contact_sheet', { periods }, null);
        return { projectId: project.id, versionId: version.id };
      },
      async lookSheetStatus(versionId) {
        const got = await api.getVersion(versionId);
        const job = got.jobs.find(j => j.job_type === 'contact_sheet');
        if (!job) return null;
        const art = job.state === 'complete' ? got.artifacts.find(a => a.job_id === job.id && a.kind === 'contact_sheet') : null;
        let url = null;
        if (art) { try { url = await api.fileUrl(art.storage_path); } catch { url = null; } }
        return { state: job.state, job, url };
      },
      // Invite someone (SQL 20261017000200): a single-use code with welcome credits for a person Ryan names; the address stays in Ryan's mail program, never here.
      // Ryagram sends the invite email itself (the send-invite function, admin only; the database binds the address to the code and limits resends). Answers
      // { status: 'sent' | 'saved', to, sends, at, message }; 'saved' = mail is not switched on, nothing was sent.
      async sendInvite(code, email) {
        const { data, error } = await client.functions.invoke('send-invite', { body: { code, email } });
        if (error) {
          let text = 'Couldn’t send the invite just now.';
          try { text = (await error.context.json()).error || text; } catch { /* keep the plain message */ }
          throw new Error(text);
        }
        return data;
      },
      adminInvitePerson(name, credits) { return run(client.rpc('admin_invite_person', { p_name: name, p_credits: credits == null ? null : credits }), 'Couldn’t make that invite.'); },
      // The guided builder (the guided-builder function: ENGINE's compileFilm and the listable catalog). A refusal carries every reason in .errors.
      async builderCall(body) {
        const { data, error } = await client.functions.invoke('guided-builder', { body });
        if (error) {
          let payload = null;
          try { payload = await error.context.json(); } catch { payload = null; }
          const err = new Error(payload?.error || (payload?.errors || []).join(' ') || 'Couldn\u2019t reach the film builder. Try again in a minute.');
          if (payload?.errors) err.errors = payload.errors;
          throw err;
        }
        return data;
      },
      builderCatalog() { return api.builderCall({ action: 'catalog' }); },
      builderDescribe(id) { return api.builderCall({ action: 'describe', dataset: id }); },
      builderCompile(request) { return api.builderCall({ action: 'compile', request }); },
      builderSources(ask) { return api.builderCall({ action: 'sources', ask }); },
      builderUploadViews(geography) { return api.builderCall({ action: 'upload_views', geography }); },     // what Ryagram offers for an uploaded spreadsheet (Ryan 12-15): film types and ENGINE's answers          // the new builder's Free column (Ryan 12-14): the person's topic against the real catalog, on the server
      // Funnel (SQL 20261017000900): Ryan's counts per step, by week and by source. Admin only.
      // The raw funnel events of the last N days, read as Ryan (the table's own admin-only policy): for the by-day page. Paged, newest first.
      async adminFunnelEvents(days) {
        const since = new Date(Date.now() - Math.min(Math.max(days || 14, 1), 60) * 864e5).toISOString();
        const rows = [];
        for (let from = 0; from < 50000; from += 1000) {
          const page = await run(client.from('funnel_events').select('at, event').gte('at', since).order('at', { ascending: false }).range(from, from + 999), 'Couldn\u2019t load the funnel.');
          rows.push(...page);
          if (page.length < 1000) return { rows, truncated: false };
        }
        return { rows, truncated: true };
      },
      adminFunnel(weeks) { return run(client.rpc('admin_funnel', { p_weeks: weeks || 8 }), 'Couldn\u2019t load the funnel.'); },
      // Render orders (PIPE-1, SQL 20261017000500/600): a full render is REQUESTED, never inserted. While auto_render is off the order waits for Ryan's approval with the credits held.
      requestFinalRender(previewJobId, key) { return run(client.rpc('request_final_render', { p_preview_job: previewJobId, p_idempotency_key: key }), 'Couldn\u2019t request the full render.'); },
      // Compilations (WEB 11-27; the page is behind the account switch 'compilations'): a person saves a REQUEST (words + folder NAMES, never a path or a video) with BUILDER's my_compilation_set (builder-compilations-server-1127),
      // and reads their own under RLS. The Ryagram app on their computer builds from it; the site never receives a clip.
      setMyCompilationRequest(projectId, request) { return run(client.rpc('my_compilation_set', { p_project: projectId, p_request: request }), 'Couldn’t save the request.'); },
      async myCompilationRequests() {
        const rows = await run(client.from('compilation_requests').select('project_id, request, updated_at').order('updated_at', { ascending: false }).limit(50), 'Couldn’t load your requests.');
        if (!Array.isArray(rows) || !rows.length) return [];
        const titles = await run(client.from('projects').select('id, title').in('id', rows.map(r => r.project_id)), 'Couldn’t load your requests.').catch(() => []);
        const by = Object.fromEntries((titles || []).map(p => [p.id, p.title]));
        // each request's newest run (what the person's computer reported: a state and counts only), by BUILDER's my_compilation_get; a failure leaves the run empty
        const runs = await Promise.all(rows.map(r => run(client.rpc('my_compilation_get', { p_project: r.project_id }), 'x').then(g => (g && g.run) || null).catch(() => null)));
        return rows.map((r, i) => ({ ...r, title: by[r.project_id] || 'A compilation', run: runs[i] }));
      },
      // Beta feedback (WEB 11-29; behind the switch 'betaFeedback'): BUILDER's my_beta_feedback_add (branch builder-beta-feedback-1129, not applied) saves one closed choice and an optional note of at most 300 characters; it answers { saved, id, left_today }.
      // my_beta_feedback_list answers the person's OWN rows, newest first, at most 50. A refusal keeps the server's fixed sentence (assets/beta-feedback.js shows it).
      addBetaFeedback(args) { return run(client.rpc('my_beta_feedback_add', { p_part: args.p_part, p_subject_kind: args.p_subject_kind, p_subject_id: args.p_subject_id, p_choice: args.p_choice, p_note: args.p_note }), 'Couldn’t send that.'); },
      myBetaFeedback() { return run(client.rpc('my_beta_feedback_list'), 'Couldn’t load your notes.'); },
      listOrders(versionId) { return run(client.from('render_orders').select('id, state, want, error_code, created_at, ended_at, version_id').eq('version_id', versionId).order('created_at', { ascending: false }), 'Couldn\u2019t load the render requests.'); },
      orderStatus(id) { return run(client.rpc('render_order_status', { p_order: id }), 'Couldn\u2019t load that render request.'); },
      cancelOrder(id) { return run(client.rpc('cancel_render_order', { p_order: id }), 'Couldn\u2019t cancel that render request.'); },
      // A delivered film as a 1-hour signed link (the get-delivery-url function signs only what the database says is the person's own, unexpired, undeleted).
      async deliveryUrl(deliveryId) {
        const { data, error } = await client.functions.invoke('get-delivery-url', { body: { delivery_id: deliveryId } });
        if (error) {
          let text = 'Couldn\u2019t open that film just now. Try again in a minute.';
          try { text = (await error.context.json()).error || text; } catch { /* keep the plain message */ }
          throw new Error(text);
        }
        return data;
      },
      // Connecting an AI (CONNECT's SQL 20261018000100): the consent page's three calls and the account page's list. App sessions only; the page never sees a token or a code.
      connectConsentCheck(request) { return run(client.rpc('connect_consent_check', { p_request: request }), 'Couldn\u2019t check that connection request.'); },
      connectConsentDecide(request, approve, scopes) { return run(client.rpc('connect_consent_decide', { p_request: request, p_approve: approve === true, p_scopes: scopes || [] }), 'Couldn\u2019t record your answer.'); },
      // Can this account use AI connections at all? CONNECT's connect_consent_check returns `invited` (connect_person_ok: invited, enabled, not an admin, not a worker) in EVERY answer, even for a request
      // that does not exist, so the site asks it about the nil request and reads that one field. No new SQL. It FAILS CLOSED: any error or a missing field means "not invited", and the
      // page then shows nothing. The server stays the real gate (connect_consent_check and decide refuse a non-invited account whatever the page does).
      // The live editor's shared draft (CONNECT 141): only these five functions, answered as { data, error: { code, message } } so the page can read the SQL's codes (PT409 stale, PT403, 22023).
      async editorRpc(name, args) {
        if (!['editor_apply_ops', 'editor_undo', 'editor_undo_all_ai', 'my_edit_ops_since', 'editor_heartbeat'].includes(name)) throw new Error('Not an editor call.');
        const { data, error } = await client.rpc(name, args);
        return { data: error ? null : data, error: error ? { code: error.code || null, message: String(error.message || '') } : null };
      },
      async connectAccess() {
        try { const r = await run(client.rpc('connect_consent_check', { p_request: '00000000-0000-0000-0000-000000000000' }), 'Couldn’t check AI access.'); return !!r && r.invited === true; } catch { return false; }
      },
      // Departments (NEXT-WEB 147, CONNECT's my_departments() and the small interest table): the server says which departments exist for this account and whether each works; 'Tell me when it's ready'
      // stores the account, the department and the time, and nothing is ever sent.
      myDepartments() { return run(client.rpc('my_departments'), 'Couldn’t load the departments.'); },
      async myDepartmentInterests() { const rows = await run(client.rpc('my_department_interests'), 'Couldn’t load that.'); return (Array.isArray(rows) ? rows : []).map(r => (typeof r === 'string' ? r : r && r.department)).filter(x => typeof x === 'string'); },
      registerDepartmentInterest(id) { return run(client.rpc('register_department_interest', { p_department: id }), 'Couldn’t save that.'); },
      withdrawDepartmentInterest(id) { return run(client.rpc('withdraw_department_interest', { p_department: id }), 'Couldn’t save that.'); },
      myConnectedAis() { return run(client.rpc('my_connected_ais'), 'Couldn\u2019t load your connected AIs.'); },
      disconnectAi(clientId) { return run(client.rpc('disconnect_ai', { p_client_id: clientId }), 'Couldn\u2019t disconnect that AI.'); },
      // Signing a computer in (r9 M2 DRAFT, against a MOCK: the function names are proposals; the real device-code SQL is CONNECT's and WORKER's and does not exist yet). App sessions only.
      deviceRequestCheck(code) { return run(client.rpc('device_request_check', { p_user_code: code }), 'Couldn\u2019t check that code.'); },
      deviceDecide(code, approve) { return run(client.rpc('device_decide', { p_user_code: code, p_approve: approve === true }), 'Couldn\u2019t record your answer.'); },
      myComputers() { return run(client.rpc('my_computers'), 'Couldn\u2019t load your computers.'); },
      // r9 tester flag (WORKER's draft: account_settings.local_compute, set only by an admin; the owner reads their own row). FAILS CLOSED: an error or no row means "not a tester".
      async myLocalCompute() {
        try { const rows = await run(client.from('account_settings').select('local_compute'), 'Couldn’t load your settings.'); return Array.isArray(rows) && rows.length > 0 && rows[0].local_compute === true; } catch { return false; }
      },
      // Admin: set or clear the tester flag (r9 DRAFT, mock backend). WORKER's draft function takes a user id (admin_set_local_compute(p_user uuid, ...)); the admin types an EMAIL, so these two names are PROPOSALS
      // for an email variant and a read of the audit rows (the draft revokes direct reads of local_compute_audit). Admin only on the server; every change writes an audit row.
      adminSetLocalCompute(email, on, reason) { return run(client.rpc('admin_set_local_compute_by_email', { p_email: String(email || '').trim(), p_on: on === true, p_reason: String(reason || '').trim() }), 'Couldn’t change that account.'); },
      // The Connect-an-AI switch (SQL 20261027000900): an account's right to connect an AI, with a reason, a history and the list of who has it now. Admin only; the server is the gate.
      adminSetConnectAccess(email, on, reason) { return run(client.rpc('admin_connect_access_set', { p_email: String(email || '').trim(), p_on: on === true, p_reason: String(reason || '').trim() }), 'Couldn\u2019t change that.'); },
      adminConnectAccessAudit() { return run(client.rpc('admin_connect_access_audit'), 'Couldn\u2019t load the Connect an AI history.'); },
      adminConnectAccessList() { return run(client.rpc('admin_connect_access_list'), 'Couldn\u2019t load who can connect an AI.'); },
      // Each tester's computers (NEXT-WEB 187, SQL 20261031000100): admin only on the server.
      adminTesterDevices() { return run(client.rpc('admin_tester_devices'), 'Couldn\u2019t load the testers\u2019 computers.'); },
      adminLocalComputeAudit() { return run(client.rpc('admin_local_compute_audit'), 'Couldn’t load the tester history.'); },
      removeComputer(id) { return run(client.rpc('remove_computer', { p_token: id }), 'Couldn\u2019t remove that computer.'); },
      // Cost ledger (SQL 20261016000100): the rollup, and Ryan's limits, plans, rates and typed costs. Admin only.
      adminCostRollup(days) { return run(client.rpc('admin_cost_rollup', { p_days: days || 14 }), 'Couldn\u2019t load costs.'); },
      adminCostSetThreshold(vendor, period, limit, warnPct) { return run(client.rpc('admin_cost_set_threshold', { p_vendor: vendor || null, p_period: period, p_limit_usd: limit, p_warn_pct: warnPct || 80 }), 'Couldn\u2019t save that limit.'); },
      adminCostDeleteThreshold(id) { return run(client.rpc('admin_cost_delete_threshold', { p_id: id }), 'Couldn\u2019t remove that limit.'); },
      adminCostSetPlan(vendor, plan, monthly, startsOn, included) { return run(client.rpc('admin_cost_set_plan', { p_vendor: vendor, p_plan: plan, p_monthly_usd: monthly, p_starts_on: startsOn, p_included: included || {} }), 'Couldn\u2019t save that plan.'); },
      adminCostSetRate(vendor, kind, unitUsd, note) { return run(client.rpc('admin_cost_set_rate', { p_vendor: vendor, p_kind: kind, p_unit_usd: unitUsd, p_note: note || '' }), 'Couldn\u2019t save that rate.'); },
      adminCostRecord(vendor, amount, on, note) { return run(client.rpc('admin_cost_record', { p_vendor: vendor, p_amount_usd: amount, p_on: on, p_note: note || '' }), 'Couldn\u2019t record that cost.'); },
      adminReviewReport(id, outcome) { return run(client.rpc('admin_review_report', { p_id: id, p_outcome: outcome }), 'Couldn\u2019t update that report.'); },

      // Public film pages: opt-in per finished film. Publishing runs in the film-page function,
      // which builds the page's sources from the receipt; stopping is a plain RPC.
      async filmPage(versionId) {
        const rows = await run(client.from('film_pages').select('version_id, slug, title, published, published_at')
          .eq('version_id', versionId), 'Couldn’t load the public page.');
        return rows[0] || null;
      },
      // Which of my films have a PUBLISHED public page, for the Share row in My films (WEB 12-02): { pages: Map(version_id -> { slug, title }), compilationIds: Set(project ids) }.
      // The second read (the compilation requests, project ids only) is how a compilation is told apart from a data film: a compilation never gets a share row. Either read failing throws, so no row is shown on a guess.
      async myFilmPages() {
        const rows = await run(client.from('film_pages').select('version_id, slug, title, published').eq('published', true).limit(200), 'Couldn’t load your public pages.');
        const comps = await run(client.from('compilation_requests').select('project_id').limit(200), 'Couldn’t load your public pages.');
        return { pages: new Map(rows.map(r => [r.version_id, { slug: r.slug, title: r.title }])), compilationIds: new Set(comps.map(r => r.project_id)) };
      },
      // confirmUploaded: the owner has said yes to publishing a film made from their own upload (the page shows the film and its sources, never the data).
      async publishFilm(versionId, title, { confirmUploaded = false } = {}) {
        const { data, error } = await client.functions.invoke('film-page', { body: { version_id: versionId, title, ...(confirmUploaded ? { confirm_uploaded: true } : {}) } });
        if (error) {
          let text = 'Couldn’t publish just now.', code = null;
          try { const body = await error.context.json(); text = body.error || text; code = body.code || null; } catch { /* keep the plain message */ }
          throw Object.assign(new Error(text), { code });
        }
        return data;
      },
      // Publish, asking the owner once more when the film was made from their own upload. ask(message) -> true to go ahead. Returns { cancelled: true } when the
      // owner says no (nothing is published and no second request is sent), the publish result otherwise; any other error is thrown, never retried. The title is
      // read once, so an edit made while the question is open cannot change what gets published.
      async publishFilmWithConfirm(versionId, title, ask) {
        const fixed = String(title ?? '');
        try { return await api.publishFilm(versionId, fixed); }
        catch (err) {
          if (err.code !== 'confirm_uploaded') throw err;
          if (!ask(err.message)) return { cancelled: true };
          return api.publishFilm(versionId, fixed, { confirmUploaded: true });
        }
      },
      unpublishFilm(versionId) {
        return run(client.rpc('film_unpublish', { p_version: versionId }), 'Couldn’t stop sharing.');
      },

      // The AI editor (an Edge Function; the Anthropic key never reaches the browser).
      async askEditor(versionId, message) {
        const { data, error } = await client.functions.invoke('ai-editor', { body: { version_id: versionId, message } });
        if (error) {
          let text = 'The editor couldn’t answer just now.';
          try { text = (await error.context.json()).error || text; } catch { /* keep the plain message */ }
          throw new Error(text);
        }
        return data;
      },

      async editorHistory(versionId) {
        const sessions = await run(client.from('ai_sessions').select('id').eq('version_id', versionId), 'Couldn’t load the conversation.');
        if (!sessions.length) return [];
        return run(client.from('ai_messages').select('role, content, created_at').eq('session_id', sessions[0].id)
          .order('created_at', { ascending: true }), 'Couldn’t load the conversation.');
      },

      async fileUrl(path) {
        const data = await run(client.storage.from(ARTIFACT_BUCKET).createSignedUrl(path, SIGNED_URL_SECONDS),
          'Couldn’t open the file.');
        return data.signedUrl;
      },

      // The editor's film API (the real frames): request_film_bundle, the signed link and the job's own progress, through assets/app-film-glue.js and CONNECT's assets/app-film-api.js. Nothing is asked until the editor asks.
      filmApi(project) {
        return window.ryagramFilmGlue.build({ client, fileUrl: path => api.fileUrl(path), project });
      }
    };
    return api;
  }

  ryagramData.NOT_AVAILABLE = NOT_AVAILABLE;
  ryagramData.noRow = noRow;
  window.ryagramData = ryagramData;
})();
