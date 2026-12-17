import styles from "./TenantSelector.module.css";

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
    <div className={styles.wrapper}>
      <label htmlFor="tenant-selector" className={styles.label}>
        Active tenant
      </label>
      <select
        id="tenant-selector"
        value={activeTenant}
        onChange={(e) => onChange(e.target.value)}
        className={styles.select}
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
