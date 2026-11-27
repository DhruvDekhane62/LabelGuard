import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { FileUp, Plus } from "lucide-react";
import { api } from "../api/client";
import { DataTable } from "../components/DataTable";
import { StatusBadge } from "../components/StatusBadge";
import { useAuth } from "../hooks/useAuth";

export function ProductsPage() {
  const navigate = useNavigate();
  const qc = useQueryClient();
  const { canReviewOrAdmin, showToast } = useAuth();
  const [showCreate, setShowCreate] = useState(false);

  const { data: products = [] } = useQuery({ queryKey: ["products"], queryFn: api.listProducts });
  const { data: labels = [] } = useQuery({ queryKey: ["labels"], queryFn: api.listLabels });

  const [form, setForm] = useState({
    name: "",
    model_no: "",
    manufacturer: "",
    device_class: "Class IIa",
    udi_di: "",
    sterile: true,
    single_use: true,
    shelf_life_months: 36,
    manufacturer_address: "",
  });

  const handleImportCsv = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      const res = await api.importProductsCsv(file);
      showToast(`Imported CSV: ${res.created} created, ${res.updated} updated`);
      qc.invalidateQueries({ queryKey: ["products"] });
    } catch (err) {
      showToast(err instanceof Error ? err.message : "CSV import failed");
    }
  };

  const handleCreateProduct = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.createProduct({
        name: form.name,
        model_no: form.model_no,
        manufacturer: form.manufacturer,
        device_class: form.device_class,
        udi_di: form.udi_di,
        sterile: form.sterile,
        single_use: form.single_use,
        shelf_life_months: form.shelf_life_months,
        master_data: {
          manufacturer_address: form.manufacturer_address,
          symbol_edition: "ISO 15223-1:2021",
        },
        is_synthetic: true,
      });
      showToast("Product created");
      setShowCreate(false);
      qc.invalidateQueries({ queryKey: ["products"] });
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Create product failed");
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="eyebrow">Master Data &amp; Inventory</div>
          <h1 className="font-serif text-3xl font-semibold mt-1">Products &amp; Labels</h1>
          <p className="text-xs text-text-muted mt-1">
            Synthetic AccessGUDID-shaped product master data for academic validation.
          </p>
        </div>

        {canReviewOrAdmin && (
          <div className="flex items-center gap-2">
            <label className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl border border-border bg-panel text-xs font-medium cursor-pointer hover:border-mint/50">
              <FileUp className="w-3.5 h-3.5 text-mint" />
              Import AccessGUDID CSV
              <input type="file" accept=".csv" onChange={handleImportCsv} className="hidden" />
            </label>
            <button
              type="button"
              onClick={() => setShowCreate((s) => !s)}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-full bg-mint text-[#042027] text-xs font-bold uppercase tracking-wider"
            >
              <Plus className="w-3.5 h-3.5" />
              New Product
            </button>
          </div>
        )}
      </div>

      {showCreate && (
        <form onSubmit={handleCreateProduct} className="rounded-2xl bg-panel border border-border p-5 grid grid-cols-1 md:grid-cols-3 gap-3 text-sm">
          <input placeholder="Product Name" required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} className="rounded-lg bg-raised border border-border px-3 py-2" />
          <input placeholder="Model / REF" required value={form.model_no} onChange={(e) => setForm({ ...form, model_no: e.target.value })} className="rounded-lg bg-raised border border-border px-3 py-2" />
          <input placeholder="UDI-DI (14 digits)" required value={form.udi_di} onChange={(e) => setForm({ ...form, udi_di: e.target.value })} className="rounded-lg bg-raised border border-border px-3 py-2" />
          <input placeholder="Manufacturer" required value={form.manufacturer} onChange={(e) => setForm({ ...form, manufacturer: e.target.value })} className="rounded-lg bg-raised border border-border px-3 py-2" />
          <input placeholder="Manufacturer Address" value={form.manufacturer_address} onChange={(e) => setForm({ ...form, manufacturer_address: e.target.value })} className="rounded-lg bg-raised border border-border px-3 py-2" />
          <select value={form.device_class} onChange={(e) => setForm({ ...form, device_class: e.target.value })} className="rounded-lg bg-raised border border-border px-3 py-2">
            <option>Class I</option>
            <option>Class IIa</option>
            <option>Class IIb</option>
            <option>Class III</option>
          </select>
          <div className="md:col-span-3 flex justify-end gap-2">
            <button type="button" onClick={() => setShowCreate(false)} className="px-3 py-1.5 rounded-lg border border-border text-xs">Cancel</button>
            <button type="submit" className="px-4 py-1.5 rounded-full bg-mint text-[#042027] text-xs font-bold">Save Product</button>
          </div>
        </form>
      )}

      <div>
        <h2 className="font-serif text-xl font-semibold mb-3">Registered Devices ({products.length})</h2>
        <DataTable
          rows={products}
          rowKey={(p) => p.id}
          columns={[
            {
              key: "name",
              header: "Device",
              render: (p) => (
                <div>
                  <div className="font-semibold text-text-primary">{p.name}</div>
                  <div className="text-xs text-text-muted">REF {p.model_no} · {p.device_class}</div>
                </div>
              ),
            },
            { key: "udi", header: "UDI-DI", render: (p) => <code className="font-mono text-xs text-mint">{p.udi_di}</code> },
            { key: "mfr", header: "Manufacturer", render: (p) => <span className="text-xs text-text-secondary">{p.manufacturer}</span> },
            {
              key: "flags",
              header: "Attributes",
              render: (p) => (
                <span className="text-xs text-text-muted">
                  {p.sterile ? "Sterile" : "Non-sterile"} · {p.single_use ? "Single-use" : "Reusable"} · {p.shelf_life_months || "-"}m
                </span>
              ),
            },
          ]}
        />
      </div>

      <div>
        <h2 className="font-serif text-xl font-semibold mb-3">Labels &amp; Versions ({labels.length})</h2>
        <DataTable
          rows={labels}
          rowKey={(l) => l.id}
          columns={[
            {
              key: "product",
              header: "Product / Type",
              render: (l) => (
                <div>
                  <div className="font-semibold text-text-primary">{l.product_name || l.product_id}</div>
                  <div className="text-xs text-text-muted">{l.label_type}</div>
                </div>
              ),
            },
            {
              key: "market",
              header: "Market / Lang",
              render: (l) => (
                <span className="text-xs font-medium">
                  {l.market_code} · {l.language_code?.toUpperCase()}
                </span>
              ),
            },
            {
              key: "versions",
              header: "Versions",
              render: (l) => (
                <div className="flex flex-wrap gap-2">
                  {l.versions.map((v) => (
                    <button
                      key={v.id}
                      type="button"
                      onClick={() => navigate(`/review/${v.id}`)}
                      className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-raised border border-border text-xs hover:border-mint/50"
                    >
                      <span className="font-mono">v{v.version_no}</span>
                      <StatusBadge state={v.state} escalated={v.escalated} />
                    </button>
                  ))}
                </div>
              ),
            },
          ]}
        />
      </div>
    </div>
  );
}
