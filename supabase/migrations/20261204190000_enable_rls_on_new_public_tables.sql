create or replace function public.rls_auto_enable()
returns event_trigger
language plpgsql
security definer
set search_path = pg_catalog
as $$
declare
    cmd record;
    tbl name;
begin
    for cmd in
        select *
        from pg_event_trigger_ddl_commands()
        where command_tag in ('CREATE TABLE', 'CREATE TABLE AS', 'SELECT INTO')
          and object_type in ('table', 'partitioned table')
    loop
        if cmd.schema_name = 'public' then
            select c.relname
            into tbl
            from pg_catalog.pg_class c
            where c.oid = cmd.objid;

            if tbl is not null then
                execute format(
                    'alter table %I.%I enable row level security',
                    cmd.schema_name,
                    tbl
                );
            end if;
        end if;
    end loop;
end;
$$;

revoke all on function public.rls_auto_enable()
from public, anon, authenticated, service_role;

drop event trigger if exists ensure_rls;

create event trigger ensure_rls
on ddl_command_end
when tag in ('CREATE TABLE', 'CREATE TABLE AS', 'SELECT INTO')
execute function public.rls_auto_enable();
