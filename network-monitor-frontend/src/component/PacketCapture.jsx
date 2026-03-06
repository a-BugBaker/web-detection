import React, { useState, useEffect, useRef, useCallback } from 'react';
import {
  BarChart, Bar, PieChart, Pie, Cell,
  XAxis, YAxis, CartesianGrid, Tooltip, Legend,
  ResponsiveContainer
} from 'recharts';
import {
  Play, Square, RefreshCw, Pause, Search, Filter,
  Globe, Server, Activity,
  Layers, Database, Shield, Wifi
} from 'lucide-react';
import axios from 'axios';
import './PacketCapture.css';

const API_BASE_URL = 'http://localhost:5000/api';

// 协议颜色映射
const PROTOCOL_COLORS = {
  'TCP': '#3b82f6',
  'UDP': '#10b981',
  'ICMP': '#f59e0b',
  'DNS': '#a855f7',
  'ARP': '#84cc16',
  'HTTP': '#ef4444',
  'HTTPS': '#06b6d4',
  'SSH': '#6366f1',
  'FTP': '#ec4899',
  'SMTP': '#14b8a6',
  'Other': '#6b7280'
};

// 应用颜色映射
const APP_COLORS = {
  'HTTP': '#ef4444',
  'HTTPS/TLS': '#06b6d4',
  'DNS': '#a855f7',
  'SSH': '#6366f1',
  'FTP': '#ec4899',
  'SMTP': '#14b8a6',
  'MySQL': '#f97316',
  'Redis': '#dc2626',
  'MongoDB': '#22c55e',
  'PostgreSQL': '#0ea5e9',
  'RDP': '#8b5cf6',
  'Unknown': '#6b7280'
};

const PacketCapture = ({ token }) => {
  // ========== 状态定义 ==========
  const [isCapturing, setIsCapturing] = useState(false);
  const [isPaused, setIsPaused] = useState(false);
  const [captureStatus, setCaptureStatus] = useState(null);
  const [filterStr, setFilterStr] = useState('');
  const [searchKeyword, setSearchKeyword] = useState('');
  
  // 抓包数量
  const [captureCount, setCaptureCount] = useState(0);  // 0表示持续抓包
  
  // 数据状态
  const [packetList, setPacketList] = useState([]);
  const [protocolDist, setProtocolDist] = useState([]);
  const [topHosts, setTopHosts] = useState([]);
  const [topSessions, setTopSessions] = useState([]);
  const [appDist, setAppDist] = useState([]);
  const [dnsQueries, setDnsQueries] = useState([]);
  const [httpHosts, setHttpHosts] = useState([]);
  const [tlsSni, setTlsSni] = useState([]);
  
  // 当前显示的子标签
  const [activeSubTab, setActiveSubTab] = useState('packets');
  
  // 自动滚动
  const [autoScroll, setAutoScroll] = useState(true);
  const packetListRef = useRef(null);
  
  // 刷新间隔
  const refreshIntervalRef = useRef(null);

  // ========== API 请求头 ==========
  const authHeaders = {
    headers: { Authorization: `Bearer ${token}` }
  };

  // ========== 抓包控制 ==========
  const startCapture = async () => {
    try {
      const response = await axios.post(
        `${API_BASE_URL}/capture/start`,
        { 
          filter: filterStr || null, 
          count: captureCount,  // 抓包数量，0表示持续抓包
          reset: true 
        },
        authHeaders
      );
      if (response.data.status === 'started' || response.data.status === 'already_running') {
        setIsCapturing(true);
        setIsPaused(false);
        startPolling();
      }
    } catch (error) {
      console.error('启动抓包失败:', error);
      alert('启动抓包失败: ' + (error.response?.data?.error || '未知错误'));
    }
  };

  const stopCapture = async () => {
    try {
      await axios.post(`${API_BASE_URL}/capture/stop`, {}, authHeaders);
      setIsCapturing(false);
      stopPolling();
    } catch (error) {
      console.error('停止抓包失败:', error);
    }
  };

  const resetStats = async () => {
    try {
      await axios.post(`${API_BASE_URL}/capture/reset`, {}, authHeaders);
      setPacketList([]);
      setProtocolDist([]);
      setTopHosts([]);
      setTopSessions([]);
      setAppDist([]);
      setDnsQueries([]);
      setHttpHosts([]);
      setTlsSni([]);
    } catch (error) {
      console.error('重置统计失败:', error);
    }
  };

  // ========== 数据获取 ==========
  const fetchAllData = useCallback(async () => {
    if (isPaused) return;
    
    try {
      const response = await axios.get(`${API_BASE_URL}/capture/all`, authHeaders);
      const data = response.data;
      
      // 更新抓包状态
      setCaptureStatus(data.capture_status);
      setIsCapturing(data.capture_status?.is_running || false);
      
      // 更新实时包列表
      if (data.packet_list?.packets) {
        setPacketList(data.packet_list.packets);
      }
      
      // 更新协议分布
      if (data.protocol_distribution?.protocols) {
        const protoData = data.protocol_distribution.protocols.map(p => ({
          name: p.protocol,
          value: p.count,
          percent: p.percent,
          color: PROTOCOL_COLORS[p.protocol] || PROTOCOL_COLORS['Other']
        }));
        setProtocolDist(protoData);
      }
      
      // 更新 Top Hosts
      if (data.top_hosts?.hosts) {
        setTopHosts(data.top_hosts.hosts);
      }
      
      // 更新 Top Sessions
      if (data.top_sessions?.sessions) {
        setTopSessions(data.top_sessions.sessions);
      }
      
      // 更新应用分布
      if (data.app_distribution?.apps) {
        const appData = data.app_distribution.apps.map(a => ({
          name: a.app || a.name,
          value: a.count || a.value,
          percent: a.percent,
          color: a.color || APP_COLORS[a.app] || APP_COLORS['Unknown']
        }));
        setAppDist(appData);
      }
      
      // 更新 DNS 查询
      if (data.dns_queries?.queries) {
        setDnsQueries(data.dns_queries.queries);
      }
      
    } catch (error) {
      console.error('获取抓包数据失败:', error);
    }
  }, [token, isPaused]);

  // 单独获取 HTTP Hosts 和 TLS SNI
  const fetchHttpAndTls = async () => {
    try {
      const [httpRes, tlsRes] = await Promise.all([
        axios.get(`${API_BASE_URL}/capture/http-hosts?limit=20`, authHeaders),
        axios.get(`${API_BASE_URL}/capture/tls-sni?limit=20`, authHeaders)
      ]);
      setHttpHosts(httpRes.data.hosts || []);
      setTlsSni(tlsRes.data.sni_list || []);
    } catch (error) {
      console.error('获取HTTP/TLS数据失败:', error);
    }
  };

  // ========== 轮询控制 ==========
  const startPolling = () => {
    if (refreshIntervalRef.current) return;
    fetchAllData();
    refreshIntervalRef.current = setInterval(fetchAllData, 1000);
  };

  const stopPolling = () => {
    if (refreshIntervalRef.current) {
      clearInterval(refreshIntervalRef.current);
      refreshIntervalRef.current = null;
    }
  };

  // ========== 生命周期 ==========
  
  useEffect(() => {
    // 初始获取状态
    const checkStatus = async () => {
      try {
        const response = await axios.get(`${API_BASE_URL}/capture/status`, authHeaders);
        if (response.data.is_running) {
          setIsCapturing(true);
          startPolling();
        }
      } catch (error) {
        console.error('获取抓包状态失败:', error);
      }
    };
    checkStatus();
    
    return () => stopPolling();
  }, [token]);

  // 自动滚动
  useEffect(() => {
    if (autoScroll && packetListRef.current) {
      packetListRef.current.scrollTop = packetListRef.current.scrollHeight;
    }
  }, [packetList, autoScroll]);

  // 当切换到应用层分析时获取额外数据
  useEffect(() => {
    if (activeSubTab === 'application') {
      fetchHttpAndTls();
    }
  }, [activeSubTab]);

  // ========== 辅助函数 ==========
  const formatBytes = (bytes) => {
    if (bytes === 0) return '0 B';
    const k = 1024;
    const sizes = ['B', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
  };

  // 过滤数据包
  const filteredPackets = packetList.filter(pkt => {
    if (!searchKeyword) return true;
    const keyword = searchKeyword.toLowerCase();
    return (
      pkt.src_ip?.toLowerCase().includes(keyword) ||
      pkt.dst_ip?.toLowerCase().includes(keyword) ||
      pkt.protocol?.toLowerCase().includes(keyword) ||
      pkt.info?.toLowerCase().includes(keyword)
    );
  });

  // ========== 渲染子组件 ==========
  
  // 抓包控制栏
  const renderControls = () => (
    <div className="capture-controls">
      <div className="control-left">
        {!isCapturing ? (
          <button onClick={startCapture} className="btn btn-green">
            <Play size={16} />
            <span>开始抓包</span>
          </button>
        ) : (
          <button onClick={stopCapture} className="btn btn-red">
            <Square size={16} />
            <span>停止抓包</span>
          </button>
        )}
        
        <button 
          onClick={() => setIsPaused(!isPaused)} 
          className={`btn ${isPaused ? 'btn-yellow' : 'btn-gray'}`}
          disabled={!isCapturing}
        >
          <Pause size={16} />
          <span>{isPaused ? '继续' : '暂停'}</span>
        </button>
        
        <button onClick={resetStats} className="btn btn-gray">
          <RefreshCw size={16} />
          <span>重置</span>
        </button>
      </div>
      
      <div className="control-center">
        {/* 抓包数量 */}
        <div className="count-input-group">
          <span className="count-label">数量:</span>
          <input
            type="number"
            value={captureCount}
            onChange={(e) => setCaptureCount(Math.max(0, parseInt(e.target.value) || 0))}
            placeholder="0=持续"
            className="count-input"
            disabled={isCapturing}
            min="0"
          />
          <span className="count-hint">{captureCount === 0 ? '持续' : `${captureCount}包`}</span>
        </div>
        
        <div className="filter-input-group">
          <Filter size={16} />
          <input
            type="text"
            value={filterStr}
            onChange={(e) => setFilterStr(e.target.value)}
            placeholder="BPF 过滤器 (如: tcp port 80)"
            className="filter-input"
            disabled={isCapturing}
          />
        </div>
      </div>
      
      <div className="control-right">
        {captureStatus && (
          <div className="capture-stats">
            <span className="stat-item">
              <Activity size={14} />
              {captureStatus.packet_count || 0} 包
            </span>
            <span className="stat-item">
              <Database size={14} />
              {formatBytes(captureStatus.total_bytes || 0)}
            </span>
          </div>
        )}
      </div>
    </div>
  );

  // 子标签导航
  const renderSubTabs = () => (
    <div className="sub-tabs">
      <button 
        onClick={() => setActiveSubTab('packets')}
        className={`sub-tab ${activeSubTab === 'packets' ? 'active' : ''}`}
      >
        <Layers size={16} />
        <span>实时包列表</span>
      </button>
      <button 
        onClick={() => setActiveSubTab('protocol')}
        className={`sub-tab ${activeSubTab === 'protocol' ? 'active' : ''}`}
      >
        <Shield size={16} />
        <span>协议分布</span>
      </button>
      <button 
        onClick={() => setActiveSubTab('hosts')}
        className={`sub-tab ${activeSubTab === 'hosts' ? 'active' : ''}`}
      >
        <Server size={16} />
        <span>Top 主机</span>
      </button>
      <button 
        onClick={() => setActiveSubTab('sessions')}
        className={`sub-tab ${activeSubTab === 'sessions' ? 'active' : ''}`}
      >
        <Wifi size={16} />
        <span>Top 会话</span>
      </button>
      {/* <button 
        onClick={() => setActiveSubTab('application')}
        className={`sub-tab ${activeSubTab === 'application' ? 'active' : ''}`}
      >
        <Globe size={16} />
        <span>应用分析</span>
      </button> */}
      <button 
        onClick={() => setActiveSubTab('dns')}
        className={`sub-tab ${activeSubTab === 'dns' ? 'active' : ''}`}
      >
        <Search size={16} />
        <span>DNS 统计</span>
      </button>
    </div>
  );

  // 实时包列表
  const renderPacketList = () => (
    <div className="packet-list-container">
      <div className="packet-list-header">
        <div className="search-box">
          <Search size={16} />
          <input
            type="text"
            value={searchKeyword}
            onChange={(e) => setSearchKeyword(e.target.value)}
            placeholder="搜索 IP、协议、信息..."
            className="search-input"
          />
        </div>
        <div className="list-options">
          <label className="auto-scroll-toggle">
            <input
              type="checkbox"
              checked={autoScroll}
              onChange={(e) => setAutoScroll(e.target.checked)}
            />
            <span>自动滚动</span>
          </label>
          <span className="packet-count">{filteredPackets.length} 条记录</span>
        </div>
      </div>
      
      <div className="packet-table-wrapper" ref={packetListRef}>
        <table className="packet-table">
          <thead>
            <tr>
              <th style={{ width: '60px' }}>序号</th>
              <th style={{ width: '100px' }}>时间</th>
              <th style={{ width: '140px' }}>源 IP</th>
              <th style={{ width: '60px' }}>源端口</th>
              <th style={{ width: '140px' }}>目标 IP</th>
              <th style={{ width: '60px' }}>目标端口</th>
              <th style={{ width: '80px' }}>协议</th>
              <th style={{ width: '70px' }}>大小</th>
              <th>信息</th>
            </tr>
          </thead>
          <tbody>
            {filteredPackets.map((pkt, index) => (
              <tr 
                key={pkt.id || index}
                className={`packet-row protocol-${pkt.protocol?.toLowerCase()}`}
              >
                <td>{index + 1}</td>
                <td>{pkt.time || (typeof pkt.timestamp === 'number' ? new Date(pkt.timestamp * 1000).toLocaleTimeString('zh-CN', {hour: '2-digit', minute: '2-digit', second: '2-digit'}) : pkt.timestamp)}</td>
                <td>{pkt.src_ip || '-'}</td>
                <td>{pkt.src_port || '-'}</td>
                <td>{pkt.dst_ip || '-'}</td>
                <td>{pkt.dst_port || '-'}</td>
                <td>
                  <span 
                    className="protocol-badge"
                    style={{ backgroundColor: PROTOCOL_COLORS[pkt.protocol] || PROTOCOL_COLORS['Other'] }}
                  >
                    {pkt.protocol}
                  </span>
                </td>
                <td>{pkt.length} B</td>
                <td className="info-cell">{pkt.info || '-'}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {filteredPackets.length === 0 && (
          <div className="empty-message">
            <Layers size={48} />
            <p>{isCapturing ? '等待数据包...' : '点击"开始抓包"开始捕获'}</p>
          </div>
        )}
      </div>
      
    </div>
  );

  // 协议分布
  const renderProtocolDist = () => (
    <div className="analysis-grid">
      <div className="chart-card">
        <h3 className="chart-title">协议分布饼图</h3>
        {protocolDist.length > 0 ? (
          <ResponsiveContainer width="100%" height={300}>
            <PieChart>
              <Pie
                data={protocolDist}
                cx="50%"
                cy="50%"
                outerRadius={100}
                innerRadius={50}
                dataKey="value"
                label={({ name, percent }) => `${name} ${percent.toFixed(1)}%`}
              >
                {protocolDist.map((entry, index) => (
                  <Cell key={`cell-${index}`} fill={entry.color} />
                ))}
              </Pie>
              <Tooltip formatter={(value) => [value, '数量']} />
            </PieChart>
          </ResponsiveContainer>
        ) : (
          <div className="empty-chart">暂无数据</div>
        )}
      </div>
      
      <div className="chart-card">
        <h3 className="chart-title">协议统计详情</h3>
        <div className="protocol-stats-list">
          {protocolDist.map((proto, index) => (
            <div key={index} className="protocol-stat-item">
              <div className="stat-left">
                <div className="color-dot" style={{ backgroundColor: proto.color }}></div>
                <span className="proto-name">{proto.name}</span>
              </div>
              <div className="stat-right">
                <span className="proto-count">{proto.value.toLocaleString()}</span>
                <span className="proto-percent">{proto.percent.toFixed(1)}%</span>
              </div>
              <div className="stat-bar">
                <div 
                  className="stat-bar-fill" 
                  style={{ width: `${proto.percent}%`, backgroundColor: proto.color }}
                ></div>
              </div>
            </div>
          ))}
          {protocolDist.length === 0 && (
            <div className="empty-message small">暂无协议数据</div>
          )}
        </div>
      </div>
    </div>
  );

  // Top 主机
  const renderTopHosts = () => (
    <div className="analysis-grid">
      <div className="chart-card">
        <h3 className="chart-title">Top 10 主机 (按流量)</h3>
        {topHosts.length > 0 ? (
          <ResponsiveContainer width="100%" height={300}>
            <BarChart data={topHosts.slice(0, 10)} layout="vertical">
              <CartesianGrid strokeDasharray="3 3" stroke="#374151" />
              <XAxis type="number" stroke="#9ca3af" tickFormatter={(v) => formatBytes(v)} />
              <YAxis 
                type="category" 
                dataKey="ip" 
                stroke="#9ca3af" 
                width={120}
                tick={{ fontSize: 11 }}
              />
              <Tooltip formatter={(value) => [formatBytes(value), '']} />
              <Legend />
              <Bar dataKey="bytes_in" fill="#10b981" name="入站" stackId="a" />
              <Bar dataKey="bytes_out" fill="#3b82f6" name="出站" stackId="a" />
            </BarChart>
          </ResponsiveContainer>
        ) : (
          <div className="empty-chart">暂无数据</div>
        )}
      </div>
      
      <div className="chart-card">
        <h3 className="chart-title">主机详情</h3>
        <div className="host-table-wrapper">
          <table className="data-table">
            <thead>
              <tr>
                <th>IP 地址</th>
                <th>入站</th>
                <th>出站</th>
                <th>总流量</th>
                <th>包数</th>
              </tr>
            </thead>
            <tbody>
              {topHosts.slice(0, 10).map((host, index) => (
                <tr key={index}>
                  <td className="ip-cell">{host.ip}</td>
                  <td className="green">{formatBytes(host.bytes_in)}</td>
                  <td className="blue">{formatBytes(host.bytes_out)}</td>
                  <td>{formatBytes(host.total_bytes)}</td>
                  <td>{host.packet_count}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {topHosts.length === 0 && (
            <div className="empty-message small">暂无主机数据</div>
          )}
        </div>
      </div>
    </div>
  );

  // Top 会话
  const renderTopSessions = () => (
    <div className="chart-card full-width">
      <h3 className="chart-title">Top 10 会话 (五元组)</h3>
      <div className="session-table-wrapper">
        <table className="data-table sessions-table">
          <thead>
            <tr>
              <th>排名</th>
              <th>源 IP</th>
              <th>源端口</th>
              <th>目标 IP</th>
              <th>目标端口</th>
              <th>协议</th>
              <th>数据量</th>
              <th>包数</th>
            </tr>
          </thead>
          <tbody>
            {topSessions.slice(0, 10).map((session, index) => (
              <tr key={index}>
                <td className="rank">#{index + 1}</td>
                <td className="ip-cell center">{session.src_ip}</td>
                <td>{session.src_port}</td>
                <td className="ip-cell center">{session.dst_ip}</td>
                <td>{session.dst_port}</td>
                <td>
                  <span 
                    className="protocol-badge"
                    style={{ backgroundColor: PROTOCOL_COLORS[session.protocol] || PROTOCOL_COLORS['Other'] }}
                  >
                    {session.protocol}
                  </span>
                </td>
                <td>{formatBytes(session.bytes)}</td>
                <td>{session.packets}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {topSessions.length === 0 && (
          <div className="empty-message">暂无会话数据</div>
        )}
      </div>
    </div>
  );

  // 应用层分析
  /*const renderApplication = () => (
    <div className="app-analysis-container">
      //应用饼图
      <div className="analysis-grid">
        <div className="chart-card">
          <h3 className="chart-title">应用层协议分布</h3>
          {appDist.length > 0 ? (
            <ResponsiveContainer width="100%" height={280}>
              <PieChart>
                <Pie
                  data={appDist}
                  cx="50%"
                  cy="50%"
                  outerRadius={90}
                  innerRadius={40}
                  dataKey="value"
                  label={({ name, percent }) => `${name} ${percent.toFixed(1)}%`}
                >
                  {appDist.map((entry, index) => (
                    <Cell key={`cell-${index}`} fill={entry.color} />
                  ))}
                </Pie>
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
          ) : (
            <div className="empty-chart">暂无数据</div>
          )}
        </div>
        
        <div className="chart-card">
          <h3 className="chart-title">应用统计</h3>
          <div className="app-stats-list">
            {appDist.map((app, index) => (
              <div key={index} className="app-stat-item">
                <div className="color-dot" style={{ backgroundColor: app.color }}></div>
                <span className="app-name">{app.name}</span>
                <span className="app-count">{app.value.toLocaleString()}</span>
                <span className="app-percent">{app.percent.toFixed(1)}%</span>
              </div>
            ))}
            {appDist.length === 0 && (
              <div className="empty-message small">暂无应用数据</div>
            )}
          </div>
        </div>
      </div>
      
      
      // HTTP Hosts 和 TLS SNI
      <div className="analysis-grid">
        <div className="chart-card">
          <h3 className="chart-title">HTTP Host 统计</h3>
          <div className="host-list">
            {httpHosts.map((item, index) => (
              <div key={index} className="host-item">
                <span className="host-rank">#{index + 1}</span>
                <span className="host-name">{item.host}</span>
                <span className="host-count">{item.count} 次</span>
              </div>
            ))}
            {httpHosts.length === 0 && (
              <div className="empty-message small">暂无 HTTP 数据</div>
            )}
          </div>
        </div>
        
        <div className="chart-card">
          <h3 className="chart-title">TLS/HTTPS SNI 统计</h3>
          <div className="host-list">
            {tlsSni.map((item, index) => (
              <div key={index} className="host-item">
                <span className="host-rank">#{index + 1}</span>
                <span className="host-name">{item.sni}</span>
                <span className="host-count">{item.count} 次</span>
              </div>
            ))}
            {tlsSni.length === 0 && (
              <div className="empty-message small">暂无 TLS 数据</div>
            )}
          </div>
        </div>
      </div>
    </div>
  ); */

  // DNS 统计
  const renderDnsStats = () => (
    <div className="dns-analysis-container">
      <div className="chart-card full-width">
        <h3 className="chart-title">DNS 查询统计</h3>
        <div className="dns-table-wrapper">
          <table className="data-table dns-table">
            <thead>
              <tr>
                <th>排名</th>
                <th>域名</th>
                <th>查询次数</th>
                <th>占比</th>
              </tr>
            </thead>
            <tbody>
              {dnsQueries.map((query, index) => {
                const total = dnsQueries.reduce((sum, q) => sum + q.count, 0);
                const percent = total > 0 ? ((query.count / total) * 100).toFixed(1) : 0;
                return (
                  <tr key={index}>
                    <td className="rank">#{index + 1}</td>
                    <td className="domain-cell">{query.domain}</td>
                    <td>{query.count}</td>
                    <td>
                      <div className="percent-bar-container">
                        <div 
                          className="percent-bar" 
                          style={{ width: `${percent}%` }}
                        ></div>
                        <span className="percent-text">{percent}%</span>
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
          {dnsQueries.length === 0 && (
            <div className="empty-message">暂无 DNS 查询数据</div>
          )}
        </div>
      </div>
      
      {/* DNS 查询柱状图 */}
      {dnsQueries.length > 0 && (
        <div className="chart-card full-width">
          <h3 className="chart-title">DNS 查询排行</h3>
          <ResponsiveContainer width="100%" height={300}>
            <BarChart data={dnsQueries.slice(0, 15)} layout="vertical">
              <CartesianGrid strokeDasharray="3 3" stroke="#374151" />
              <XAxis type="number" stroke="#9ca3af" />
              <YAxis 
                type="category" 
                dataKey="domain" 
                stroke="#9ca3af"
                width={200}
                tick={{ fontSize: 11 }}
              />
              <Tooltip />
              <Bar dataKey="count" fill="#a855f7" name="查询次数" />
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}
    </div>
  );

  // ========== 主渲染 ==========
  return (
    <div className="packet-capture-container">
      {renderControls()}
      {renderSubTabs()}
      
      <div className="content-area">
        {activeSubTab === 'packets' && renderPacketList()}
        {activeSubTab === 'protocol' && renderProtocolDist()}
        {activeSubTab === 'hosts' && renderTopHosts()}
        {activeSubTab === 'sessions' && renderTopSessions()}
        {/*{activeSubTab === 'application' && renderApplication()}*/}
        {activeSubTab === 'dns' && renderDnsStats()}
      </div>
    </div>
  );
};

export default PacketCapture;
