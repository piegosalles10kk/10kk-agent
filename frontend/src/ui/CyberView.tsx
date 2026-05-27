import React, { useState, useEffect } from 'react';
import {
  ShieldAlert,
  ShieldCheck,
  Lock,
  Unlock,
  AlertTriangle,
  FileWarning,
  Eye,
  Shield,
  Zap,
  Globe,
  Radar,
  Bug,
  Search,
  Filter,
  CheckCircle,
  XCircle,
  Clock,
  MoreVertical,
  Radio,
  Play,
  Plus,
  Trash2,
  RefreshCw
} from 'lucide-react';
import { cyberApi as defaultApi, CyberIncident, VulnerabilityReport, SecurityPolicy, ScannerConfig, ScanJob, SecurityFinding, RiskReport } from '../services/cyber';

interface CyberViewProps {
  api?: typeof defaultApi;
}

const CyberView: React.FC<CyberViewProps> = ({ api = defaultApi }) => {
  const [incidents, setIncidents] = useState<CyberIncident[]>([]);
  const [vulnerabilities, setVulnerabilities] = useState<VulnerabilityReport[]>([]);
  const [policies, setPolicies] = useState<SecurityPolicy[]>([]);
  const [scanners, setScanners] = useState<ScannerConfig[]>([]);
  const [scans, setScans] = useState<ScanJob[]>([]);
  const [findings, setFindings] = useState<SecurityFinding[]>([]);
  const [riskReport, setRiskReport] = useState<RiskReport | null>(null);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState<'incidents' | 'vulnerabilities' | 'policies' | 'scanners'>('incidents');
  const [scanUrl, setScanUrl] = useState('');
  const [activeScannerId, setActiveScannerId] = useState<string>('');

  useEffect(() => {
    fetchData();
  }, []);

  const fetchData = async () => {
    try {
      const [ins, vuls, pols, scnrs, scns, fnds] = await Promise.all([
        api.getIncidents(),
        api.getVulnerabilities(),
        api.getPolicies(),
        api.getScanners().catch(() => [] as ScannerConfig[]),
        api.getScans().catch(() => [] as ScanJob[]),
        api.getFindings().catch(() => [] as SecurityFinding[]),
      ]);
      setIncidents(ins);
      setVulnerabilities(vuls);
      setPolicies(pols);
      setScanners(scnrs);
      setScans(scns);
      setFindings(fnds);
      if (scnrs.length > 0 && !activeScannerId) setActiveScannerId(scnrs[0].id);
    } catch (error) {
      console.error('Error fetching cyber data:', error);
    } finally {
      setLoading(false);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-full text-slate-400 bg-slate-950">
        <div data-testid="loading-spinner" className="animate-spin rounded-full h-8 w-8 border-b-2 border-rose-500"></div>
      </div>
    );
  }

  return (
    <div className="p-8 h-full overflow-y-auto bg-slate-950 text-slate-300 font-sans">
      <div className="max-w-7xl mx-auto">
        <header className="mb-10 flex justify-between items-end">
          <div>
            <div className="flex items-center gap-3 mb-2">
              <div className="p-2 bg-rose-500/10 rounded-lg text-rose-500 border border-rose-500/20">
                <Shield size={24} />
              </div>
              <h1 className="text-3xl font-black text-white tracking-tight">SECURITY COMMAND CENTER</h1>
            </div>
            <p className="text-slate-500 text-sm font-mono uppercase tracking-widest">Global Defense System | Active Monitoring</p>
          </div>
          <div className="flex gap-4">
            <div className="text-right">
              <div className="text-[10px] text-slate-500 uppercase font-bold mb-1">Threat Level</div>
              <div className="text-xs font-bold text-amber-500 px-3 py-1 bg-amber-500/10 border border-amber-500/20 rounded-full flex items-center gap-2">
                <Radar size={12} className="animate-pulse" /> ELEVATED
              </div>
            </div>
          </div>
        </header>

        {/* Stats Grid */}
        <div className="grid grid-cols-1 md:grid-cols-4 gap-6 mb-10">
          <StatCard icon={ShieldAlert} label="Active Incidents" value={incidents.filter(i => i.status === 'open').length.toString()} color="text-rose-500" border="border-rose-500/20" bg="bg-rose-500/5" />
          <StatCard icon={Bug} label="Vulnerabilities" value={vulnerabilities.length.toString()} color="text-amber-500" border="border-amber-500/20" bg="bg-amber-500/5" />
          <StatCard icon={ShieldCheck} label="Active Policies" value={policies.filter(p => p.is_active).length.toString()} color="text-emerald-500" border="border-emerald-500/20" bg="bg-emerald-500/5" />
          <StatCard icon={Zap} label="Response Time" value="48ms" color="text-blue-500" border="border-blue-500/20" bg="bg-blue-500/5" />
        </div>

        {/* Tabs */}
        <div className="mb-8">
          <div className="flex gap-8 border-b border-slate-800">
            <TabButton active={activeTab === 'incidents'} onClick={() => setActiveTab('incidents')} label="Live Incidents" count={incidents.length} />
            <TabButton active={activeTab === 'vulnerabilities'} onClick={() => setActiveTab('vulnerabilities')} label="Vulnerability Reports" count={vulnerabilities.length} />
            <TabButton active={activeTab === 'policies'} onClick={() => setActiveTab('policies')} label="Global Policies" count={policies.length} />
            <TabButton active={activeTab === 'scanners'} onClick={() => setActiveTab('scanners')} label="Scanners" count={scans.length} />
          </div>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
          {/* Main Content Area */}
          <div className="lg:col-span-2 space-y-6">
            {activeTab === 'incidents' && (
              <div className="space-y-4">
                {(incidents || []).length === 0 ? (
                  <EmptyState message="No active incidents detected. All systems green." />
                ) : (
                  (incidents || []).map(incident => (
                    <IncidentRow key={incident.id} incident={incident} />
                  ))
                )}
              </div>
            )}

            {activeTab === 'vulnerabilities' && (
              <div className="space-y-4">
                {(vulnerabilities || []).length === 0 ? (
                  <EmptyState message="No vulnerabilities found in recent scans." />
                ) : (
                  (vulnerabilities || []).map(vul => (
                    <VulnerabilityRow key={vul.id} vul={vul} />
                  ))
                )}
              </div>
            )}

            {activeTab === 'policies' && (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {(policies || []).map(policy => (
                  <PolicyCard key={policy.id} policy={policy} />
                ))}
                <button onClick={async () => {
                  const name = prompt("Policy name:") ?? "";
                  const ruleType = prompt("Rule type (allowlist/blocklist/threshold):") ?? "blocklist";
                  if (name) { try { await api.createPolicy({ name, rule_type: ruleType }); fetchData(); } catch{} }
                }} className="border border-dashed border-slate-800 rounded-3xl p-8 flex flex-col items-center justify-center text-slate-600 hover:text-slate-400 hover:border-slate-700 transition-all cursor-pointer">
                  <Lock size={32} className="mb-4 opacity-20" />
                  <span className="font-bold text-sm">Define New Security Rule</span>
                </button>
              </div>
            )}

            {activeTab === 'scanners' && (
              <div className="space-y-6">
                <div className="bg-slate-900/40 border border-slate-800 rounded-3xl p-6">
                  <h3 className="font-bold text-white mb-4 flex items-center gap-2">
                    <Radio size={18} className="text-rose-400" />
                    Vulnerability Scanners
                  </h3>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-6">
                    {scanners.map(scanner => (
                      <div key={scanner.id} className="bg-slate-800/40 border border-slate-700 rounded-2xl p-4 flex justify-between items-center">
                        <div>
                          <div className="font-bold text-white text-sm">{scanner.name}</div>
                          <div className="text-[10px] text-slate-500 font-mono">{scanner.scanner_type.toUpperCase()} | {scanner.base_url}</div>
                        </div>
                        <button
                          onClick={async () => { try { await api.deleteScanner(scanner.id); fetchData(); } catch{} }}
                          className="p-2 hover:bg-slate-700 rounded-lg text-slate-500 hover:text-rose-400"
                        >
                          <Trash2 size={14} />
                        </button>
                      </div>
                    ))}
                    <button onClick={async () => {
                      const name = prompt("Scanner name:") ?? "";
                      const scannerType = prompt("Type (zap/openvas):") ?? "zap";
                      const baseUrl = prompt("Base URL (e.g. http://zap:8080):") ?? "";
                      if (name && baseUrl) { try { await api.createScanner({ name, scanner_type: scannerType, base_url: baseUrl }); fetchData(); } catch{} }
                    }} className="border border-dashed border-slate-700 rounded-2xl p-4 flex items-center justify-center text-slate-600 hover:text-slate-400 hover:border-slate-600 transition-all cursor-pointer">
<Plus size={16} />
                  <span className="font-bold text-sm ml-2">Add Scanner</span>
                    </button>
                  </div>

                  <div className="border-t border-slate-800 pt-4">
                    <h4 className="text-sm font-bold text-white mb-3">Start Security Scan</h4>
                    <div className="flex gap-3">
                      <select
                        value={activeScannerId}
                        onChange={e => setActiveScannerId(e.target.value)}
                        className="bg-slate-900 border border-slate-700 rounded-xl p-3 text-sm text-white"
                      >
                        {scanners.map(s => <option key={s.id} value={s.id}>{s.name}</option>)}
                      </select>
                      <input
                        type="text"
                        placeholder="Target URL (e.g. https://example.com)"
                        value={scanUrl}
                        onChange={e => setScanUrl(e.target.value)}
                        className="flex-1 bg-slate-900 border border-slate-700 rounded-xl p-3 text-sm text-white"
                      />
                      <button
                        onClick={async () => {
                          if (!scanUrl || !activeScannerId) return;
                          try { await api.startScan(activeScannerId, scanUrl); setScanUrl(''); fetchData(); } catch {}
                        }}
                        className="bg-rose-600 text-white px-6 py-3 rounded-xl font-bold hover:bg-rose-500 transition-all flex items-center gap-2"
                      >
                        <Play size={16} /> Scan
                      </button>
                    </div>
                  </div>
                </div>

                {scans.length > 0 && (
                  <div className="bg-slate-900/40 border border-slate-800 rounded-3xl p-6">
                    <h3 className="font-bold text-white mb-4 flex items-center gap-2">
                      <RefreshCw size={18} className="text-blue-400" />
                      Scan Jobs
                    </h3>
                    <div className="space-y-3">
                      {scans.map(scan => (
                        <div key={scan.id} className="flex justify-between items-center p-4 bg-slate-800/40 rounded-xl border border-slate-700">
                          <div>
                            <div className="text-sm font-mono text-slate-300 truncate max-w-[300px]">{scan.target_url}</div>
                            <div className="text-[10px] text-slate-500 mt-1">
                              Findings: {scan.findings_count} | {scan.started_at ? new Date(scan.started_at).toLocaleString() : 'Pending'}
                            </div>
                          </div>
                          <span className={`text-[10px] font-black px-3 py-1 rounded-full uppercase ${
                            scan.status === 'completed' ? 'bg-emerald-500/10 text-emerald-500' :
                            scan.status === 'running' ? 'bg-blue-500/10 text-blue-400' :
                            scan.status === 'failed' ? 'bg-rose-500/10 text-rose-500' :
                            'bg-slate-800 text-slate-500'
                          }`}>
                            {scan.status}
                          </span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {findings.length > 0 && (
                  <div className="bg-slate-900/40 border border-slate-800 rounded-3xl p-6">
                    <h3 className="font-bold text-white mb-4 flex items-center gap-2">
                      <Bug size={18} className="text-amber-400" />
                      Security Findings ({findings.length})
                    </h3>
                    <div className="space-y-3">
                      {findings.slice(0, 10).map(finding => (
                        <div key={finding.id} className="flex justify-between items-center p-4 bg-slate-800/40 rounded-xl border border-slate-700">
                          <div>
                            <div className="text-sm font-bold text-white">{finding.title}</div>
                            <div className="text-[10px] text-slate-500">{finding.affected_target || 'N/A'} | {finding.cve_id || 'No CVE'}</div>
                          </div>
                          <span className={`text-[10px] font-black px-3 py-1 rounded-full uppercase ${
                            finding.severity === 'critical' ? 'bg-rose-500/10 text-rose-500' :
                            finding.severity === 'high' ? 'bg-amber-500/10 text-amber-500' :
                            finding.severity === 'medium' ? 'bg-yellow-500/10 text-yellow-500' :
                            'bg-slate-800 text-slate-500'
                          }`}>
                            {finding.severity}
                          </span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                <div className="text-right">
                  <button
                    onClick={async () => { try { const r = await api.generateRiskReport(); setRiskReport(r); } catch{} }}
                    className="bg-rose-600/20 text-rose-400 px-4 py-2 rounded-xl font-bold text-sm hover:bg-rose-600/30 transition-all"
                  >
                    Generate Risk Report
                  </button>
                </div>
                {riskReport && (
                  <div className="bg-slate-900/40 border border-rose-500/20 rounded-3xl p-6">
                    <h3 className="font-bold text-white mb-3">Risk Report</h3>
                    <div className="grid grid-cols-5 gap-4 mb-4">
                      <div className="text-center"><div className="text-rose-500 text-2xl font-black">{riskReport.critical_count}</div><div className="text-[10px] text-slate-500">Critical</div></div>
                      <div className="text-center"><div className="text-amber-500 text-2xl font-black">{riskReport.high_count}</div><div className="text-[10px] text-slate-500">High</div></div>
                      <div className="text-center"><div className="text-yellow-500 text-2xl font-black">{riskReport.medium_count}</div><div className="text-[10px] text-slate-500">Medium</div></div>
                      <div className="text-center"><div className="text-blue-400 text-2xl font-black">{riskReport.low_count}</div><div className="text-[10px] text-slate-500">Low</div></div>
                      <div className="text-center"><div className="text-emerald-400 text-2xl font-black">{riskReport.risk_score}</div><div className="text-[10px] text-slate-500">Score</div></div>
                    </div>
                    {riskReport.recommendations.map((r, i) => (
                      <div key={i} className="text-xs text-slate-400 flex items-center gap-2 mt-1">
                        <AlertTriangle size={10} className="text-amber-400" /> {r}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>

          {/* Sidebar / Threat Map */}
          <div className="space-y-8">
            <div className="bg-slate-900/50 border border-slate-800 rounded-3xl p-6">
              <h3 className="text-xs font-black text-slate-500 uppercase tracking-widest mb-6 flex items-center gap-2">
                <Globe size={14} /> Threat Map Overview
              </h3>
              <div className="aspect-square bg-slate-950 rounded-2xl border border-slate-800 relative overflow-hidden flex items-center justify-center">
                <Radar size={120} className="text-rose-500/20 animate-spin-slow" />
                <div className="absolute inset-0 flex items-center justify-center">
                   <div className="w-1 h-1 bg-rose-500 rounded-full shadow-[0_0_10px_rose-500] absolute top-1/4 left-1/3"></div>
                   <div className="w-1 h-1 bg-amber-500 rounded-full shadow-[0_0_10px_amber-500] absolute top-1/2 left-2/3"></div>
                   <div className="w-1 h-1 bg-rose-500 rounded-full shadow-[0_0_10px_rose-500] absolute bottom-1/3 left-1/4"></div>
                </div>
                <div className="absolute bottom-4 left-4 right-4 flex justify-between text-[10px] font-mono text-slate-600">
                  <span>SCANNING...</span>
                  <span className="text-rose-500">3 HOSTS AT RISK</span>
                </div>
              </div>
            </div>

            <div className="bg-slate-900/50 border border-slate-800 rounded-3xl p-6">
              <h3 className="text-xs font-black text-slate-500 uppercase tracking-widest mb-6 flex items-center gap-2">
                <Zap size={14} /> Automatic Response Log
              </h3>
              <div className="space-y-4">
                <LogItem time="12:04" action="Blocked IP 182.xx.xx.xx" status="Success" />
                <LogItem time="11:42" action="Patched Vulnerability CVE-2024-xxx" status="Success" />
                <LogItem time="09:15" action="Isolated Agent Dev-01" status="Success" />
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

const StatCard = ({ icon: Icon, label, value, color, border, bg }: any) => (
  <div className={`${bg} border ${border} p-6 rounded-3xl transition-all hover:scale-[1.02] cursor-default`}>
    <div className="flex items-center gap-2 text-slate-500 mb-2">
      <Icon size={14} />
      <span className="text-[10px] font-black uppercase tracking-wider">{label}</span>
    </div>
    <div className={`text-3xl font-black ${color}`}>{value}</div>
  </div>
);

const TabButton = ({ active, onClick, label, count }: any) => (
  <button 
    onClick={onClick}
    className={`pb-4 text-sm font-bold transition-all border-b-2 flex items-center gap-2 ${
      active ? 'border-rose-500 text-white' : 'border-transparent text-slate-500 hover:text-slate-400'
    }`}
  >
    {label}
    <span className={`text-[10px] px-2 py-0.5 rounded-full ${active ? 'bg-rose-500 text-white' : 'bg-slate-800 text-slate-500'}`}>
      {count}
    </span>
  </button>
);

const IncidentRow = ({ incident }: { incident: CyberIncident }) => (
  <div className="bg-slate-900/40 border border-slate-800 p-5 rounded-3xl flex items-center justify-between hover:border-slate-700 transition-all group">
    <div className="flex items-center gap-5">
      <div className={`p-3 rounded-2xl ${
        incident.severity === 'critical' ? 'bg-rose-500/20 text-rose-500 border-rose-500/20' :
        incident.severity === 'high' ? 'bg-amber-500/20 text-amber-500 border-amber-500/20' :
        'bg-slate-800 text-slate-400 border-slate-700'
      } border`}>
        <ShieldAlert size={20} />
      </div>
      <div>
        <div className="font-bold text-white mb-1 group-hover:text-rose-400 transition-colors">{incident.title}</div>
        <div className="flex items-center gap-3 text-[10px] font-mono uppercase tracking-wider text-slate-500">
          <span className="flex items-center gap-1"><Radar size={10} /> {incident.source}</span>
          <span>•</span>
          <span className="flex items-center gap-1"><Clock size={10} /> {new Date(incident.created_at).toLocaleTimeString()}</span>
        </div>
      </div>
    </div>
    <div className="flex items-center gap-6">
      <div className={`text-[10px] font-black px-3 py-1 rounded-full uppercase ${
        incident.status === 'open' ? 'bg-rose-500/10 text-rose-500' : 'bg-emerald-500/10 text-emerald-500'
      }`}>
        {incident.status}
      </div>
      <button className="p-2 text-slate-600 hover:text-white transition-colors">
        <MoreVertical size={16} />
      </button>
    </div>
  </div>
);

const VulnerabilityRow = ({ vul }: { vul: VulnerabilityReport }) => (
  <div className="bg-slate-900/40 border border-slate-800 p-5 rounded-3xl flex items-center justify-between">
    <div className="flex items-center gap-5">
      <div className="p-3 bg-amber-500/10 text-amber-500 border border-amber-500/10 rounded-2xl">
        <Bug size={20} />
      </div>
      <div>
        <div className="font-bold text-white mb-1">{vul.target_name}</div>
        <div className="text-xs text-slate-500">{vul.target_type} • Risk Score: {vul.risk_score}</div>
      </div>
    </div>
    <button className="text-[10px] font-black bg-slate-800 hover:bg-slate-700 text-slate-400 hover:text-white px-4 py-2 rounded-xl uppercase transition-all">
      View Remediation
    </button>
  </div>
);

const PolicyCard = ({ policy }: { policy: SecurityPolicy }) => (
  <div className="bg-slate-900/40 border border-slate-800 p-6 rounded-3xl space-y-4">
    <div className="flex justify-between items-start">
      <div className="p-2 bg-emerald-500/10 text-emerald-500 rounded-xl">
        <ShieldCheck size={16} />
      </div>
      <div className={`w-2 h-2 rounded-full ${policy.is_active ? 'bg-emerald-500' : 'bg-slate-700'}`}></div>
    </div>
    <div>
      <div className="font-bold text-white text-sm mb-1">{policy.name}</div>
      <div className="text-[10px] text-slate-500 font-mono uppercase">{policy.rule_type}</div>
    </div>
  </div>
);

const EmptyState = ({ message }: { message: string }) => (
  <div className="py-20 text-center bg-slate-900/20 border border-dashed border-slate-800 rounded-3xl">
    <ShieldCheck size={48} className="mx-auto mb-4 text-slate-800" />
    <p className="text-slate-600 font-bold">{message}</p>
  </div>
);

const LogItem = ({ time, action, status }: any) => (
  <div className="flex items-center justify-between text-[10px] font-mono">
    <div className="flex gap-3">
      <span className="text-slate-600">{time}</span>
      <span className="text-slate-400">{action}</span>
    </div>
    <span className="text-emerald-500/80">{status}</span>
  </div>
);

export default CyberView;
