-- Composite same-owner foreign keys and supporting indexes to prevent cross-tenant references.
-- Runs before 20261212000300_rls_and_grants.sql: each migration applies in its own
-- transaction, so if a push stopped between the two, client roles must not already be able
-- to write rows these constraints would reject.

alter table public.brand_kits
  add constraint brand_kits_id_user_id_key unique (id, user_id);

alter table public.generations
  add constraint generations_id_user_id_key unique (id, user_id);

alter table public.content_items
  add constraint content_items_id_user_id_key unique (id, user_id);

alter table public.brand_assets
  add constraint brand_assets_brand_kit_user_fkey
  foreign key (brand_kit_id, user_id)
  references public.brand_kits (id, user_id)
  on delete cascade;

alter table public.generations
  add constraint generations_brand_kit_user_fkey
  foreign key (brand_kit_id, user_id)
  references public.brand_kits (id, user_id)
  on delete set null (brand_kit_id);

alter table public.content_items
  add constraint content_items_generation_user_fkey
  foreign key (generation_id, user_id)
  references public.generations (id, user_id)
  on delete cascade;

alter table public.content_items
  add constraint content_items_source_content_user_fkey
  foreign key (source_content_id, user_id)
  references public.content_items (id, user_id)
  on delete set null (source_content_id);

create index brand_assets_brand_kit_id_idx
  on public.brand_assets (brand_kit_id);

create index content_items_generation_id_idx
  on public.content_items (generation_id);

create index content_items_source_content_id_idx
  on public.content_items (source_content_id);
