interface TenantSelectorProps {
  tenants: string[];
  activeTenant: string;
  onChange: (tenantId: string) => void;
}

export function TenantSelector({
  tenants,
  activeTenant,
  onChange,
}: TenantSelectorProps) {
  return (
    <div className="flex items-center gap-2.5">
      <label
        htmlFor="tenant-selector"
        className="text-xs font-medium text-[#8B9BB0]"
      >
        Active tenant
      </label>
      <select
        id="tenant-selector"
        value={activeTenant}
        onChange={(e) => onChange(e.target.value)}
        className="rounded-md border border-[#22303C] bg-[#111A22] px-3 py-1.5 font-mono text-xs text-[#E6EDF3] outline-none transition-colors focus:border-[#10B981] focus:ring-1 focus:ring-[#10B981]"
      >
        {tenants.map((tenant) => (
          <option key={tenant} value={tenant}>
            {tenant}
          </option>
        ))}
      </select>
    </div>
  );
}
