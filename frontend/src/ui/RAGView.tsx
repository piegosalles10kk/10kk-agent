import React, { useState, useEffect } from 'react';
import { 
  Database, 
  Search, 
  Folder, 
  RefreshCw, 
  FileText, 
  Plus, 
  ChevronRight,
  ExternalLink,
  Brain
} from 'lucide-react';
import { ragApi, Repository, RAGDocument, RAGRetrievalResponse } from '../services/rag';

const RAGView: React.FC = () => {
  const [repositories, setRepositories] = useState<Repository[]>([]);
  const [activeRepoId, setActiveRepoId] = useState<string | null>(null);
  const [documents, setDocuments] = useState<RAGDocument[]>([]);
  const [query, setQuery] = useState('');
  const [searchResults, setSearchResults] = useState<RAGRetrievalResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [searching, setSearching] = useState(false);

  useEffect(() => {
    fetchData();
  }, []);

  const fetchData = async () => {
    try {
      const repos = await ragApi.getRepositories();
      setRepositories(repos);
      if (repos.length > 0 && !activeRepoId) {
        setActiveRepoId(repos[0].id);
      }
    } catch (error) {
      console.error('Error fetching RAG data:', error);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (activeRepoId) {
      fetchDocuments(activeRepoId);
    }
  }, [activeRepoId]);

  const fetchDocuments = async (repoId: string) => {
    try {
      const docs = await ragApi.getDocuments(repoId);
      setDocuments(docs);
    } catch (error) {
      console.error('Error fetching documents:', error);
    }
  };

  const handleSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!query) return;
    setSearching(true);
    try {
      const results = await ragApi.query(query, activeRepoId || undefined);
      setSearchResults(results);
    } catch (error) {
      console.error('Error searching RAG:', error);
    } finally {
      setSearching(false);
    }
  };

  const handleIndex = async (id: string) => {
    try {
      await ragApi.triggerIndexing(id);
      fetchDocuments(id);
    } catch (error) {
      console.error('Error triggering indexing:', error);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-full text-slate-400">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-cyan-500"></div>
      </div>
    );
  }

  return (
    <div className="p-8 h-full overflow-y-auto bg-slate-950 text-slate-100">
      <div className="max-w-6xl mx-auto">
        <header className="mb-10 flex justify-between items-start">
          <div>
            <div className="flex items-center gap-3 mb-2">
              <div className="p-2 bg-cyan-500/20 rounded-lg text-cyan-400 shadow-[0_0_15px_rgba(6,182,212,0.2)]">
                <Brain size={28} />
              </div>
              <h1 className="text-3xl font-bold bg-clip-text text-transparent bg-gradient-to-r from-cyan-400 to-blue-500">
                Knowledge Base & RAG
              </h1>
            </div>
            <p className="text-slate-400">Gerenciamento de repositórios vetoriais e indexação de conhecimento para agentes.</p>
          </div>
          <button className="bg-cyan-600 hover:bg-cyan-500 text-white px-6 py-3 rounded-2xl font-bold flex items-center gap-2 transition-all shadow-lg shadow-cyan-500/20">
            <Plus size={20} />
            Novo Repositório
          </button>
        </header>

        <div className="grid grid-cols-1 lg:grid-cols-[300px_1fr] gap-8">
          <aside className="space-y-4">
            <h2 className="text-xs font-bold uppercase tracking-wider text-slate-500 mb-4 px-2">Repositórios</h2>
            {repositories.map(repo => (
              <button
                key={repo.id}
                onClick={() => setActiveRepoId(repo.id)}
                className={`w-full flex items-center gap-3 p-4 rounded-2xl transition-all border ${
                  activeRepoId === repo.id 
                    ? 'bg-cyan-500/10 border-cyan-500/30 text-cyan-400' 
                    : 'bg-white/5 border-white/5 text-slate-400 hover:bg-white/10'
                }`}
              >
                <Folder size={18} />
                <span className="text-sm font-semibold truncate">{repo.name}</span>
                {activeRepoId === repo.id && <ChevronRight size={16} className="ml-auto" />}
              </button>
            ))}
          </aside>

          <main className="space-y-8">
            <section className="bg-slate-900/50 border border-white/5 rounded-3xl p-6">
              <h3 className="text-lg font-bold mb-6 flex items-center gap-2">
                <Search size={20} className="text-cyan-400" />
                Busca Semântica
              </h3>
              <form onSubmit={handleSearch} className="flex gap-4 mb-6">
                <input
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  placeholder="Pergunte qualquer coisa ao conhecimento indexado..."
                  className="flex-1 bg-white/5 border border-white/10 rounded-2xl px-6 py-3 focus:outline-none focus:border-cyan-500/50 transition-all"
                />
                <button 
                  type="submit"
                  disabled={searching}
                  className="bg-cyan-600 hover:bg-cyan-500 disabled:opacity-50 text-white px-8 py-3 rounded-2xl font-bold transition-all flex items-center gap-2"
                >
                  {searching ? <RefreshCw size={20} className="animate-spin" /> : <Search size={20} />}
                  Buscar
                </button>
              </form>

              {searchResults && (
                <div className="space-y-4 animate-in fade-in slide-in-from-top-2">
                  <h4 className="text-xs font-bold text-slate-500 uppercase">Resultados ({searchResults.results.length})</h4>
                  {searchResults.results.map((res, i) => (
                    <div key={i} className="p-4 bg-white/5 rounded-2xl border border-white/5 hover:border-cyan-500/20 transition-all group">
                      <p className="text-slate-300 text-sm leading-relaxed mb-2">{res.text}</p>
                      <div className="flex items-center gap-4 text-[10px] font-bold uppercase">
                        <span className="text-cyan-500">Score: {(res.score * 100).toFixed(1)}%</span>
                        <span className="text-slate-500 group-hover:text-slate-400 flex items-center gap-1">
                          <FileText size={10} /> Fonte: Documento Local
                        </span>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </section>

            <section className="bg-slate-900/50 border border-white/5 rounded-3xl p-6">
              <div className="flex justify-between items-center mb-6">
                <h3 className="text-lg font-bold flex items-center gap-2">
                  <Database size={20} className="text-cyan-400" />
                  Arquivos Indexados
                </h3>
                <button 
                  onClick={() => activeRepoId && handleIndex(activeRepoId)}
                  className="text-xs font-bold text-cyan-400 hover:text-cyan-300 flex items-center gap-2 transition-all"
                >
                  <RefreshCw size={14} />
                  Reindexar Agora
                </button>
              </div>

              {documents.length === 0 ? (
                <div className="text-center py-10 text-slate-500 italic text-sm">
                  Nenhum documento encontrado neste repositório.
                </div>
              ) : (
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  {documents.map(doc => (
                    <div key={doc.id} className="flex items-center justify-between p-4 bg-white/5 rounded-2xl border border-white/5">
                      <div className="flex items-center gap-3 truncate">
                        <FileText size={18} className="text-slate-500" />
                        <span className="text-sm font-medium truncate">{doc.filename}</span>
                      </div>
                      <span className={`px-2 py-1 rounded-full text-[8px] font-bold uppercase ${
                        doc.status === 'completed' ? 'bg-emerald-500/20 text-emerald-500' : 'bg-amber-500/20 text-amber-500'
                      }`}>
                        {doc.status}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </section>
          </main>
        </div>
      </div>
    </div>
  );
};

export default RAGView;
