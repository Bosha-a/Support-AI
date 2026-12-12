-- Core user-owned tables, enum/format checks, keyset indexes, and updated_at triggers.

-- Redefine the base trigger helper: timezone('utc', now()) yields a timestamp without
-- time zone, which a timestamptz column then reads in the session's time zone, so any
-- non-UTC session stored a shifted updated_at. now() is already the correct instant.
create or replace function public.set_updated_at()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
  new.updated_at = now();
  return new;
end;
$$;

create table public.provider_credentials (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  provider text not null check (provider in ('gemini', 'openai')),
  vault_secret_id uuid not null unique,
  key_hint text not null check (char_length(key_hint) = 5 and left(key_hint, 1) = '…'),
  status text not null default 'unverified' check (status in ('unverified', 'valid', 'invalid')),
  last_verified_at timestamptz,
  last_error_code text check (
    last_error_code is null or last_error_code ~ '^[a-z][a-z0-9_]*(\.[a-z0-9_]+)+$'
  ),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (user_id, provider)
);

create trigger set_updated_at
  before update on public.provider_credentials
  for each row execute function public.set_updated_at();

alter table public.provider_credentials enable row level security;

create table public.brand_kits (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  name text not null check (char_length(btrim(name)) >= 1),
  colors jsonb not null check (jsonb_typeof(colors) = 'array'),
  fonts jsonb not null check (jsonb_typeof(fonts) = 'object'),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create unique index brand_kits_user_lower_name_idx
  on public.brand_kits (user_id, lower(name));

create index brand_kits_user_created_id_idx
  on public.brand_kits (user_id, created_at desc, id desc);

create trigger set_updated_at
  before update on public.brand_kits
  for each row execute function public.set_updated_at();

alter table public.brand_kits enable row level security;

create table public.brand_assets (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  brand_kit_id uuid not null,
  kind text not null check (kind in ('primary', 'light', 'icon')),
  storage_path text not null unique check (split_part(storage_path, '/', 1) = user_id::text),
  mime_type text not null,
  width integer not null check (width > 0),
  height integer not null check (height > 0),
  byte_size integer not null check (byte_size > 0),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (brand_kit_id, kind)
);

create trigger set_updated_at
  before update on public.brand_assets
  for each row execute function public.set_updated_at();

alter table public.brand_assets enable row level security;

create table public.generations (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  brand_kit_id uuid,
  brand_kit_snapshot jsonb not null check (jsonb_typeof(brand_kit_snapshot) = 'object'),
  platform text not null check (platform in ('facebook', 'instagram', 'linkedin')),
  provider text not null check (provider in ('gemini', 'openai')),
  text_model text not null check (char_length(text_model) between 1 and 100),
  image_model text check (image_model is null or char_length(image_model) between 1 and 100),
  brief text not null check (char_length(brief) between 10 and 2000),
  goal text not null check (goal in ('awareness', 'promotion', 'engagement', 'announcement')),
  call_to_action text check (call_to_action is null or char_length(call_to_action) <= 120),
  include_hashtags boolean not null,
  output text not null check (output in ('caption', 'caption_and_image')),
  logo_overlay jsonb,
  status text not null default 'queued' check (
    status in ('queued', 'running', 'succeeded', 'partially_succeeded', 'failed', 'canceled')
  ),
  stage text check (stage is null or stage in ('caption', 'image', 'saving')),
  error jsonb,
  cancel_requested boolean not null default false,
  idempotency_key text check (
    idempotency_key is null or idempotency_key ~ '^[A-Za-z0-9_-]{8,128}$'
  ),
  request_hash text,
  started_at timestamptz,
  finished_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create unique index generations_user_idempotency_key_idx
  on public.generations (user_id, idempotency_key)
  where idempotency_key is not null;

create index generations_user_created_id_idx
  on public.generations (user_id, created_at desc, id desc);

create trigger set_updated_at
  before update on public.generations
  for each row execute function public.set_updated_at();

alter table public.generations enable row level security;

create table public.content_items (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  generation_id uuid not null,
  source_content_id uuid,
  platform text not null check (platform in ('facebook', 'instagram', 'linkedin')),
  provider text not null check (provider in ('gemini', 'openai')),
  text_model text not null check (char_length(text_model) between 1 and 100),
  image_model text check (image_model is null or char_length(image_model) between 1 and 100),
  caption text not null,
  original_caption text not null,
  hashtags text[] not null default '{}',
  -- Not unique: caption-only regeneration keeps the source image (feature 014, FR-005),
  -- so a source item and its successor reference the same file.
  image_path text check (
    image_path is null or split_part(image_path, '/', 1) = user_id::text
  ),
  image_width integer check (image_width is null or image_width > 0),
  image_height integer check (image_height is null or image_height > 0),
  brand_kit_snapshot jsonb not null check (jsonb_typeof(brand_kit_snapshot) = 'object'),
  is_favorite boolean not null default false,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  check (
    (image_path is null) = (image_width is null)
    and (image_path is null) = (image_height is null)
  )
);

create index content_items_user_created_id_idx
  on public.content_items (user_id, created_at desc, id desc);

create index content_items_user_fav_created_id_idx
  on public.content_items (user_id, is_favorite, created_at desc, id desc);

create trigger set_updated_at
  before update on public.content_items
  for each row execute function public.set_updated_at();

alter table public.content_items enable row level security;
