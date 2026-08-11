"use client";

import { useState, useEffect } from "react";

export default function Dashboard() {
  const [topic, setTopic] = useState("");
  
  // Search State
  const [searchResults, setSearchResults] = useState(null);
  const [isSearching, setIsSearching] = useState(false);
  const [searchError, setSearchError] = useState(null);

  // Recent Runs State
  const [recentNews, setRecentNews] = useState([]);
  const [isLoadingRecent, setIsLoadingRecent] = useState(true);
  const [recentError, setRecentError] = useState(null);

  // Trigger State
  const [isTriggering, setIsTriggering] = useState(false);
  const [triggerSuccess, setTriggerSuccess] = useState(false);
  const [triggerError, setTriggerError] = useState(null);


  // Fetch recent news on load and every 5 minutes
  useEffect(() => {
    fetchRecentNews();
    const interval = setInterval(fetchRecentNews, 5 * 60 * 1000);
    return () => clearInterval(interval);
  }, []);

  const fetchRecentNews = async () => {
    try {
      setRecentError(null);
      const res = await fetch("/api/news");
      if (!res.ok) throw new Error("Failed to fetch recent news.");
      const data = await res.json();
      setRecentNews(data);
    } catch (err) {
      setRecentError(err.message);
    } finally {
      setIsLoadingRecent(false);
    }
  };

  const handleSearch = async (e) => {
    e.preventDefault();
    if (!topic.trim()) return;

    setIsSearching(true);
    setSearchError(null);
    setSearchResults(null);

    try {
      const res = await fetch(`/api/search?topic=${encodeURIComponent(topic)}`);
      const data = await res.json();
      
      if (!res.ok) {
        if (res.status === 429) {
          throw new Error("Whoa there! You've exceeded the limit of 5 live searches per minute. Please wait a moment and try again.");
        }
        throw new Error(data.error || "Failed to search news.");
      }
      
      setSearchResults(data.items);
    } catch (err) {
      setSearchError(err.message);
    } finally {
      setIsSearching(false);
    }
  };

  const handleTriggerPipeline = async () => {
    setIsTriggering(true);
    setTriggerError(null);
    setTriggerSuccess(false);

    try {
      const res = await fetch("/api/trigger", { method: "POST" });
      const data = await res.json();
      
      if (!res.ok || !data.success) {
        throw new Error(data.error || "Failed to trigger pipeline.");
      }
      
      setTriggerSuccess(true);
      // Clear success message after 10 seconds
      setTimeout(() => setTriggerSuccess(false), 10000);
    } catch (err) {
      setTriggerError(err.message);
    } finally {
      setIsTriggering(false);
    }
  };


  return (
    <div className="container">
      <header>
        <h1>AI News Automation</h1>
        <p className="subtitle">Real-time insights and automated daily digests.</p>
      </header>

      {/* Live Search Section */}
      <section className="section">
        <h2>Live Search</h2>
        <form onSubmit={handleSearch} className="search-form">
          <input
            type="text"
            className="search-input"
            placeholder="Enter a topic (e.g. Claude, Open Source Models, Apple Intelligence)..."
            value={topic}
            onChange={(e) => setTopic(e.target.value)}
          />
          <button type="submit" className="search-btn" disabled={isSearching || !topic.trim()}>
            {isSearching ? "Searching..." : "Search"}
          </button>
        </form>

        {isSearching && (
          <div className="loading">
            <div className="spinner"></div>
            <p>Fetching and summarizing latest news via Groq...</p>
          </div>
        )}

        {searchError && (
          <div className="error-message">
            {searchError}
          </div>
        )}

        {searchResults && (
          <div>
            {searchResults.length === 0 ? (
              <div className="empty-state">No relevant news found for this topic right now.</div>
            ) : (
              <div className="cards-grid">
                {searchResults.map((item, i) => (
                  <div key={i} className="news-card">
                    <div className="card-date">{item.date}</div>
                    <h3 className="card-title">{item.headline}</h3>
                    <p className="card-summary">{item.summary}</p>
                    <a href={item.source_url} target="_blank" rel="noopener noreferrer" className="card-link">
                      Read original article →
                    </a>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </section>

      {/* Recent Automated Runs Section */}
      <section className="section">
        <div className="header-actions">
          <h2>Recent Automated Runs</h2>
          <button 
            className="trigger-btn" 
            onClick={handleTriggerPipeline}
            disabled={isTriggering || triggerSuccess}
          >
            {isTriggering ? "Triggering..." : triggerSuccess ? "Triggered!" : "▶ Run Automated Pipeline"}
          </button>
        </div>

        {triggerSuccess && (
          <div className="trigger-success">
            ✅ Pipeline successfully triggered! The bot is running in the background on GitHub. 
            Check Slack in a few minutes, or refresh this page to see the new logs.
          </div>
        )}

        {triggerError && (
          <div className="error-message" style={{marginBottom: "1.5rem"}}>
            {triggerError}
          </div>
        )}
        
        {isLoadingRecent && (
          <div className="loading">
            <div className="spinner"></div>
            <p>Loading latest daily digest...</p>
          </div>
        )}

        {recentError && (
          <div className="error-message">
            {recentError}
          </div>
        )}

        {!isLoadingRecent && !recentError && (
          <div className="cards-grid">
            {recentNews.length === 0 ? (
              <div className="empty-state">No automated runs found in the database yet.</div>
            ) : (
              recentNews.map((item, i) => (
                <div key={i} className="news-card">
                  <div className="card-date">{item.date}</div>
                  <h3 className="card-title">{item.headline}</h3>
                  <p className="card-summary">{item.summary}</p>
                  <a href={item.source_url} target="_blank" rel="noopener noreferrer" className="card-link">
                    Read original article →
                  </a>
                </div>
              ))
            )}
          </div>
        )}
      </section>
    </div>
  );
}
