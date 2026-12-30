import { useState, useEffect } from 'react';

const API_URL = import.meta.env.VITE_API_URL || '';
// Owner controls show only at <site>/?owner. The server still checks the token.
const IS_OWNER = new URLSearchParams(window.location.search).has('owner');

function App() {
  const [leads, setLeads] = useState([]);
  const [hiddenIds, setHiddenIds] = useState([]);
  const [isLoading, setIsLoading] = useState(false);
  const [isFetching, setIsFetching] = useState(true);
  const [error, setError] = useState(null);
  
  const [selectedLead, setSelectedLead] = useState(null);
  const [editableDraft, setEditableDraft] = useState("");

  const fetchLeads = async () => {
    setIsFetching(true);
    try {
      // FIX 1: Pointing directly to the correct leads endpoint
      // The free backend sleeps when idle and takes about a minute to wake, so retry
      let response;
      for (let attempt = 0; attempt < 8; attempt++) {
        response = await fetch(`${API_URL}/api/leads`).catch(() => null);
        if (response?.ok) break;
        await new Promise((resolve) => setTimeout(resolve, 10000));
      }
      if (!response?.ok) throw new Error('Failed to fetch leads');
      const data = await response.json();
      setLeads(data.data);
      setHiddenIds(data.hidden_missing_company || []);
      setError(null);
    } catch (err) {
      setError(err.message);
    } finally {
      setIsFetching(false);
    }
  };

  useEffect(() => {
    fetchLeads();
  }, []);

  useEffect(() => {
    if (selectedLead && selectedLead.draft_text) {
      setEditableDraft(selectedLead.draft_text);
    } else {
      setEditableDraft("");
    }
  }, [selectedLead]);

  const runAgent = async () => {
    const token = window.prompt('Admin token:');
    if (!token) return;
    setIsLoading(true);
    try {
      const response = await fetch(`${API_URL}/api/run-agent`, { method: 'POST', headers: { 'X-Admin-Token': token } });
      if (!response.ok) throw new Error('Agent execution failed');
      await response.json();
      fetchLeads();
    } catch (err) {
      alert("Error running agent: " + err.message);
    } finally {
      setIsLoading(false);
    }
  };

  const copyDraft = async () => {
    try {
      await navigator.clipboard.writeText(editableDraft);
      alert('Draft copied.');
    } catch {
      alert('Could not copy. Select the text and copy it manually.');
    }
  };

  const handleApprove = async (leadId) => {
    const token = window.prompt('Admin token:');
    if (!token) return;
    try {
      // FIX 2: Pointing to the correct /api/approve endpoint
      const response = await fetch(`${API_URL}/api/approve/${leadId}`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-Admin-Token': token,
        },
        body: JSON.stringify({ draft_text: editableDraft })
      });
      if (!response.ok) throw new Error('Approval failed');
      
      setSelectedLead(null); 
      fetchLeads(); 
    } catch (err) {
      alert("Error approving lead: " + err.message);
    }
  };

  return (
    <div className="min-h-screen bg-gray-900 text-white p-4 md:p-8 font-sans relative">
      <div className="max-w-7xl mx-auto">
        
        <header className="flex flex-wrap gap-4 justify-between items-center mb-8 border-b border-gray-700 pb-6">
          <div>
            <h1 className="text-3xl font-bold bg-clip-text text-transparent bg-gradient-to-r from-blue-400 to-purple-500">
              SalesCatalyst AI
            </h1>
            <p className="text-gray-400 text-sm mt-2">Agentic Orchestration & CRM Intelligence</p>
          </div>
          {IS_OWNER && (
          <div className="flex gap-4">
            <button 
              onClick={runAgent}
              disabled={isLoading}
              className={`px-6 py-3 rounded-lg font-bold shadow-lg transition-all flex items-center gap-2 ${
                isLoading ? 'bg-gray-700 text-gray-400 cursor-not-allowed' : 'bg-blue-600 hover:bg-blue-500 text-white'
              }`}
            >
              {isLoading ? ' Agent is Thinking...' : ' Run AI Co-Pilot'}
            </button>
          </div>
          )}
        </header>

        {error && (
          <div className="bg-red-900/50 border border-red-500 text-red-200 p-4 rounded-lg mb-6">
            Connection Error: {error}. Is your Python backend running?
          </div>
        )}

        {hiddenIds.length > 0 && (
          <div className="bg-yellow-900/30 border border-yellow-800 text-yellow-200 text-sm p-4 rounded-lg mb-6 break-words">
            {hiddenIds.length} {hiddenIds.length === 1 ? 'lead' : 'leads'} hidden: missing company name
            {IS_OWNER && <div className="text-xs text-yellow-400 mt-1">Lead IDs: {hiddenIds.join(', ')}</div>}
          </div>
        )}

        <div className="bg-gray-800 rounded-xl shadow-2xl border border-gray-700 overflow-x-auto">
          {isFetching ? (
            <div className="p-12 text-center text-gray-400 animate-pulse">Waking the server and syncing (can take about a minute)...</div>
          ) : (
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="bg-gray-900/50 text-gray-400 text-xs uppercase tracking-wider">
                  <th className="p-3 md:p-5 font-semibold border-b border-gray-700">Company / Role</th>
                  <th className="hidden md:table-cell p-3 md:p-5 font-semibold border-b border-gray-700">Pain Point Context</th>
                  <th className="p-3 md:p-5 font-semibold border-b border-gray-700">Agent Status</th>
                  <th className="p-3 md:p-5 font-semibold border-b border-gray-700 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="text-sm">
                {leads.map((lead, idx) => (
                  <tr key={idx} className="hover:bg-gray-700/30 border-b border-gray-700/50 transition-colors">
                    <td className="p-3 md:p-5">
                      <div className="font-bold text-gray-200 text-base">{lead.company}</div>
                      <div className="text-gray-500 text-xs mt-1">{lead.title} • {lead.company_size}</div>
                    </td>
                    <td className="hidden md:table-cell p-3 md:p-5 text-gray-400 max-w-xs truncate" title={lead.pain_point}>
                      {lead.pain_point}
                    </td>
                    <td className="p-3 md:p-5">
                      <span className={`px-3 py-1 rounded-full text-xs font-bold border whitespace-nowrap ${
                        lead.draft_status === 'Pending Approval' ? 'bg-orange-900/30 text-orange-400 border-orange-800' : 
                        lead.draft_status === 'Approved' || lead.draft_status?.includes('Email Sent') ? 'bg-green-900/30 text-green-400 border-green-800' :
                        'bg-gray-800 text-gray-500 border-gray-700'
                      }`}>
                        {lead.draft_status?.includes('Email Sent') ? 'Approved' : lead.draft_status || 'Awaiting Scan'}
                      </span>
                      
                    </td>
                    <td className="p-3 md:p-5 text-right">
                      <button 
                        onClick={() => setSelectedLead(lead)}
                        className="text-blue-400 hover:text-blue-300 font-semibold text-sm bg-blue-900/20 px-3 md:px-4 py-2 rounded transition-colors"
                      >
                        View<span className="hidden md:inline"> Intelligence</span>
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </div>

      {/* THE INTELLIGENCE MODAL */}
      {selectedLead && (
        <div className="fixed inset-0 bg-black/80 flex items-center justify-center p-4 z-50 backdrop-blur-sm">
          <div className="bg-gray-800 rounded-2xl w-full max-w-4xl border border-gray-600 shadow-2xl flex flex-col max-h-[90vh]">
            
            <div className="p-6 border-b border-gray-700 flex justify-between items-center bg-gray-800/50 rounded-t-2xl">
              <div>
                <h2 className="text-2xl font-bold text-white">Agent Insight: {selectedLead.company}</h2>
                <p className="text-gray-400 text-sm mt-1">{selectedLead.name} | {selectedLead.lead_id}</p>
              </div>
              <button onClick={() => setSelectedLead(null)} className="text-gray-400 hover:text-white text-2xl font-bold">&times;</button>
            </div>

            <div className="p-4 md:p-6 overflow-y-auto grid grid-cols-1 md:grid-cols-3 gap-6">
              
              <div className="md:col-span-1 space-y-6">
                <div className="bg-gray-900 p-4 rounded-xl border border-gray-700">
                  <h3 className="text-xs font-bold text-gray-500 uppercase tracking-wider mb-2">MongoDB Context</h3>
                  <p className="text-sm text-gray-300"><strong>Target:</strong> {selectedLead.title}</p>
                  <p className="text-sm text-gray-300 mt-2"><strong>Identified Pain Point:</strong><br/>{selectedLead.pain_point}</p>
                </div>

                <div className="bg-purple-900/20 p-4 rounded-xl border border-purple-800/50">
                  <h3 className="text-xs font-bold text-purple-400 uppercase tracking-wider mb-2">Arize Phoenix Evaluation</h3>
                  {selectedLead.evaluation ? (
                    <div className="text-sm text-gray-300 space-y-2">
                      <p className={selectedLead.evaluation.passed ? 'text-green-400 font-bold' : 'text-orange-400 font-bold'}>
                        {selectedLead.evaluation.passed ? 'PASSED' : 'FLAGGED: review carefully'}
                      </p>
                      <p>Factuality: {selectedLead.evaluation.factuality}</p>
                      <p>Leak checks: {selectedLead.evaluation.rule_issues.join(', ') || 'no issues found'}</p>
                      <p className="text-gray-400 text-xs">{selectedLead.evaluation.explanation}</p>
                      <p className="text-gray-500 text-xs">Scores the generated draft, not later edits.</p>
                    </div>
                  ) : (
                    <p className="text-sm text-gray-300">Not evaluated. Check every claim yourself.</p>
                  )}
                </div>
              </div>

              <div className="md:col-span-2 flex flex-col min-h-80">
                <div className="flex justify-between items-end mb-2">
                  <h3 className="text-xs font-bold text-blue-400 uppercase tracking-wider">Generated Artifact (Editable)</h3>
                  <span className="text-[10px] text-gray-500 uppercase">Human Override Active</span>
                </div>
                
                {selectedLead.draft_text ? (
                  <textarea 
                    value={editableDraft}
                    onChange={(e) => setEditableDraft(e.target.value)}
                    className="bg-gray-900 rounded-xl border border-gray-600 focus:border-blue-500 focus:ring-1 focus:ring-blue-500 outline-none flex-grow p-6 font-serif text-gray-200 leading-relaxed whitespace-pre-wrap resize-none transition-colors"
                  />
                ) : (
                  <div className="bg-gray-900 rounded-xl border border-gray-700 flex-grow p-6 flex items-center justify-center text-gray-500 font-sans italic text-center">
                    Agent has not drafted an email for this lead yet.
                  </div>
                )}
              </div>

            </div>

            <div className="p-4 border-t border-gray-700 bg-gray-900 rounded-b-2xl flex justify-end gap-3">
              <button onClick={() => setSelectedLead(null)} className="px-5 py-2 rounded font-semibold text-gray-300 hover:bg-gray-800">Cancel</button>
              
              {selectedLead.draft_text && (
                <button onClick={copyDraft} className="px-5 py-2 rounded font-semibold bg-blue-600 hover:bg-blue-500 text-white">
                  Copy draft
                </button>
              )}

              {IS_OWNER && selectedLead.draft_text && selectedLead.draft_status !== 'Approved' && !selectedLead.draft_status?.includes('Email Sent') && (
                <button 
                  onClick={() => handleApprove(selectedLead.lead_id)}
                  className="px-5 py-2 rounded font-semibold bg-green-600/20 text-green-400 border border-green-800 hover:bg-green-600 hover:text-white transition-colors"
                >
                  Approve
                </button>
              )}
            </div>
          </div>
        </div>
      )}

    </div>
  );
}

export default App;