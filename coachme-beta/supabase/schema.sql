-- CoachMe athlete beta. Run this once in the Supabase SQL editor.
-- The Python worker connects with the service-role key. Invite codes stay in
-- the worker's INVITE_CODES environment variable. No anon policies are added:
-- row level security is on, and the service role is the only caller.

create table if not exists public.jobs (
    id text primary key,
    invite_code text not null,
    focus text not null,
    original_name text,
    status text not null,
    stage text,
    error text,
    report_json jsonb,
    created_at timestamptz not null default now(),
    finished_at timestamptz
);

create index if not exists jobs_invite_created_idx
    on public.jobs (invite_code, created_at desc);

create table if not exists public.feedback (
    id bigint generated always as identity primary key,
    job_id text not null references public.jobs (id) on delete cascade,
    invite_code text not null,
    rating integer not null check (rating between 1 and 5),
    comment text,
    created_at timestamptz not null default now(),
    unique (job_id, invite_code)
);

create table if not exists public.reference_embeddings (
    sha256 text primary key,
    filename text not null,
    size bigint,
    tl_video_id text,
    index_id text,
    embedding jsonb not null,
    updated_at timestamptz not null default now()
);

alter table public.jobs enable row level security;
alter table public.feedback enable row level security;
alter table public.reference_embeddings enable row level security;

grant select, insert, update, delete on public.jobs to service_role;
grant select, insert, update, delete on public.feedback to service_role;
grant select, insert, update, delete on public.reference_embeddings to service_role;
grant usage, select on all sequences in schema public to service_role;

-- Private buckets. If this insert fails, create both buckets in Storage
-- and leave them private.
insert into storage.buckets (id, name, public)
values
    ('references', 'references', false),
    ('uploads', 'uploads', false)
on conflict (id) do nothing;
