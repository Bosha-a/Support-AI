-- Enable RLS, revoke default Supabase grants, and apply owner-only policies and grants.

alter table public.profiles enable row level security;
alter table public.provider_credentials enable row level security;
alter table public.brand_kits enable row level security;
alter table public.brand_assets enable row level security;
alter table public.generations enable row level security;
alter table public.content_items enable row level security;

revoke all on table
  public.profiles,
  public.provider_credentials,
  public.brand_kits,
  public.brand_assets,
  public.generations,
  public.content_items
from public, anon, authenticated;

-- profiles: read and update own row only (trigger creates, cascade deletes)
create policy profiles_select_own
  on public.profiles
  for select
  to authenticated
  using ((select auth.uid()) = id);

create policy profiles_update_own
  on public.profiles
  for update
  to authenticated
  using ((select auth.uid()) = id)
  with check ((select auth.uid()) = id);

grant select, update on table public.profiles to authenticated;

-- provider_credentials: zero grants and zero policies for client roles

-- brand_kits
create policy brand_kits_select_own
  on public.brand_kits
  for select
  to authenticated
  using ((select auth.uid()) = user_id);

create policy brand_kits_insert_own
  on public.brand_kits
  for insert
  to authenticated
  with check ((select auth.uid()) = user_id);

create policy brand_kits_update_own
  on public.brand_kits
  for update
  to authenticated
  using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id);

create policy brand_kits_delete_own
  on public.brand_kits
  for delete
  to authenticated
  using ((select auth.uid()) = user_id);

-- brand_assets
create policy brand_assets_select_own
  on public.brand_assets
  for select
  to authenticated
  using ((select auth.uid()) = user_id);

create policy brand_assets_insert_own
  on public.brand_assets
  for insert
  to authenticated
  with check ((select auth.uid()) = user_id);

create policy brand_assets_update_own
  on public.brand_assets
  for update
  to authenticated
  using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id);

create policy brand_assets_delete_own
  on public.brand_assets
  for delete
  to authenticated
  using ((select auth.uid()) = user_id);

-- generations
create policy generations_select_own
  on public.generations
  for select
  to authenticated
  using ((select auth.uid()) = user_id);

create policy generations_insert_own
  on public.generations
  for insert
  to authenticated
  with check ((select auth.uid()) = user_id);

create policy generations_update_own
  on public.generations
  for update
  to authenticated
  using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id);

create policy generations_delete_own
  on public.generations
  for delete
  to authenticated
  using ((select auth.uid()) = user_id);

-- content_items
create policy content_items_select_own
  on public.content_items
  for select
  to authenticated
  using ((select auth.uid()) = user_id);

create policy content_items_insert_own
  on public.content_items
  for insert
  to authenticated
  with check ((select auth.uid()) = user_id);

create policy content_items_update_own
  on public.content_items
  for update
  to authenticated
  using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id);

create policy content_items_delete_own
  on public.content_items
  for delete
  to authenticated
  using ((select auth.uid()) = user_id);

grant select, insert, update, delete on table
  public.brand_kits,
  public.brand_assets,
  public.generations,
  public.content_items
to authenticated;

-- Lock down future tables, sequences, and functions created by postgres in public.
alter default privileges for role postgres in schema public revoke all on tables from anon;
alter default privileges for role postgres in schema public revoke all on sequences from anon;
alter default privileges for role postgres in schema public revoke all on functions from anon;
alter default privileges for role postgres in schema public revoke truncate, references, trigger, maintain on tables from authenticated;
-- Functions are executable by PUBLIC (so by anon and authenticated) unless revoked, and
-- PostgREST exposes public functions as /rest/v1/rpc. Supabase's defaults also grant
-- EXECUTE directly to anon and authenticated; drop those for future functions. PUBLIC's
-- EXECUTE is a global default that a per-schema rule can't remove, and revoking it
-- globally would also strip extension functions, so each function in public revokes it
-- itself. supabase/tests/014_grants_and_policies.test.sql fails if any public function is
-- executable by anon or authenticated.
alter default privileges for role postgres in schema public revoke execute on functions from anon, authenticated;

-- Trigger functions don't need EXECUTE for the trigger to fire.
revoke execute on function public.set_updated_at() from public, anon, authenticated;
