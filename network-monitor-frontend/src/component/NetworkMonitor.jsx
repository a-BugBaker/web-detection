import React, { useState, useEffect } from 'react';
import {
  LineChart, Line, BarChart, Bar, PieChart, Pie, Cell,
  XAxis, YAxis, CartesianGrid, Tooltip, Legend,
  ResponsiveContainer, AreaChart, Area
} from 'recharts';
import {
  Wifi, Activity, AlertTriangle, Download, Upload, Server,
  Settings, FileDown, Radio, Clock, TrendingUp, RefreshCw,
  History, Globe, FileText, Layers
} from 'lucide-react';
import axios from 'axios';
import './NetworkMonitor.css';
import PacketCapture from './PacketCapture';

const API_BASE_URL = 'http://localhost:5000/api';

const NetworkMonitor = () => {
  // ========== 状态定义 ==========
  const [isRegisterMode, setIsRegisterMode] = useState(false);
  const [email, setEmail] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [isLoggedIn, setIsLoggedIn] = useState(false);
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [currentUser, setCurrentUser] = useState('');
  const [token, setToken] = useState('');

  const [devices, setDevices] = useState([]);
  const [trafficData, setTrafficData] = useState([]);
  const [packetStats, setPacketStats] = useState([]);
  const [alerts, setAlerts] = useState([]);
  const [currentSpeed, setCurrentSpeed] = useState({ download: 0, upload: 0 });

  const [threshold, setThreshold] = useState(85);
  const [newThreshold, setNewThreshold] = useState(85);
  const [downloadRatioThreshold, setDownloadRatioThreshold] = useState(80);
  const [newDownloadRatioThreshold, setNewDownloadRatioThreshold] = useState(80);
  const [uploadRatioThreshold, setUploadRatioThreshold] = useState(80);
  const [newUploadRatioThreshold, setNewUploadRatioThreshold] = useState(80);
  const [trafficRatio, setTrafficRatio] = useState(null);
  const [historyData, setHistoryData] = useState([]);
  const [historyStats, setHistoryStats] = useState({});
  const [historyHours, setHistoryHours] = useState(24);
  const [pingHost, setPingHost] = useState('8.8.8.8');
  const [pingResult, setPingResult] = useState(null);
  const [isPinging, setIsPinging] = useState(false);
  const [activeTab, setActiveTab] = useState('dashboard');
  const [isExporting, setIsExporting] = useState(false);
  const [speedTestProgress, setSpeedTestProgress] = useState({ 
    isRunning: false, 
    stage: '', 
    progress: 0,
    downloadProgress: 0,
    uploadProgress: 0,
    result: null 
  });
    // ========== API调用函数 ==========
    // 登录函数
  const handleLogin = async () => {
    try {
        //含有请求行和请求体
      const response = await axios.post(`${API_BASE_URL}/login`, { username, password });
      // await 后面的代码，本质上就是回调函数；整体函数是一个异步线程
      const { token: authToken, username: user } = response.data;
      setToken(authToken);
      setCurrentUser(user);
      setIsLoggedIn(true);
      // 再次加载时保持登录状态
      localStorage.setItem('authToken', authToken);
      localStorage.setItem('username', user);
    } catch (error) {
      alert('登录失败: ' + (error.response?.data?.message || '网络错误'));
    }
  };

  const handleRegister = async () => {
    if (!username || !password || !confirmPassword) {
      alert('请填写所有必填项');
      return;
    }
    if (password !== confirmPassword) {
      alert('两次密码输入不一致');
      return;
    }
    if (password.length < 6) {
      alert('密码长度至少6位');
      return;
    }
    try {
      await axios.post(`${API_BASE_URL}/register`, { username, password, email });
      alert('注册成功！请登录');
      setIsRegisterMode(false);
      setPassword('');
      setConfirmPassword('');
      setEmail('');
    } catch (error) {
      alert('注册失败: ' + (error.response?.data?.message || '网络错误'));
    }
  };

  const handleLogout = () => {
    setIsLoggedIn(false);
    setToken('');
    setCurrentUser('');
    // 清除本地存储的登录信息
    localStorage.removeItem('authToken');
    localStorage.removeItem('username');
  };

  // 获取流量数据,异步函数
  const fetchTrafficData = async () => {
    try {
      const response = await axios.get(`${API_BASE_URL}/traffic`, {
        headers: { Authorization: `Bearer ${token}` }
      });
      setTrafficData(response.data.history);
      setCurrentSpeed(response.data.current);
    } catch (error) {
      console.error('获取流量数据失败:', error);
    }
  };

  const fetchDevices = async () => {
    try {
      const response = await axios.get(`${API_BASE_URL}/devices`, {
        headers: { Authorization: `Bearer ${token}` }
      });
      setDevices(response.data);
    } catch (error) {
      console.error('获取设备列表失败:', error);
    }
  };

  const fetchAlerts = async () => {
    try {
      const response = await axios.get(`${API_BASE_URL}/alerts`, {
        headers: { Authorization: `Bearer ${token}` }
      });
      setAlerts(response.data);
    } catch (error) {
      console.error('获取预警列表失败:', error);
    }
  };

  const runSpeedTest = () => {
    if (!token) {
      alert('请先登录后再进行测速');
      return;
    }

    setSpeedTestProgress({ 
      isRunning: true, 
      stage: '准备确定测速服务器...', 
      progress: 0, 
      downloadProgress: 0,
      uploadProgress: 0,
      result: null 
    });
    
    const eventSource = new EventSource(`${API_BASE_URL}/speedtest?token=${token}`);
    
    eventSource.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        const stageDescriptions = {
          preparing: '准备确定测速服务器...',
          download_start: '正在进行下载测试...',
          download_progress: '正在进行下载测试...',
          download_complete: '下载测试完成',
          upload_start: '正在进行上传测试...',
          upload_progress: '正在进行上传测试...',
          upload_complete: '上传测试完成',
          upload_warning: '上传节点不可用，正在重试...',
          latency: '测量延迟与抖动...',
          complete: '测试完成'
        };

        setSpeedTestProgress((prev) => {
          const nextState = {
            ...prev,
            isRunning: data.stage !== 'complete' && data.stage !== 'error',
            stage: data.message || stageDescriptions[data.stage] || prev.stage,
            progress: data.progress ?? prev.progress,
            downloadProgress: data.download_progress ?? prev.downloadProgress,
            uploadProgress: data.upload_progress ?? prev.uploadProgress
          };

          const updatedResult = { ...(prev.result || {}) };

          if (data.stage === 'download_complete' && typeof data.download === 'number') {
            updatedResult.download = data.download;
            updatedResult.download_time = data.download_time;
          }

          if (data.stage === 'upload_complete' && typeof data.upload === 'number') {
            updatedResult.upload = data.upload;
            updatedResult.upload_time = data.upload_time;
          }

          if (data.stage === 'complete') {
            updatedResult.download = data.download ?? updatedResult.download;
            updatedResult.upload = data.upload ?? updatedResult.upload;
            updatedResult.download_time = data.download_time ?? updatedResult.download_time;
            updatedResult.upload_time = data.upload_time ?? updatedResult.upload_time;
            updatedResult.ping = data.ping;
            updatedResult.jitter = data.jitter;
            nextState.isRunning = false;
          }

          if (Object.keys(updatedResult).length > 0) {
            nextState.result = updatedResult;
          }

          if (data.stage === 'error') {
            nextState.stage = data.message || '测试失败';
            nextState.isRunning = false;
          }

          return nextState;
        });

        if (data.stage === 'complete') {
          eventSource.close();
        }

        if (data.stage === 'error') {
          eventSource.close();
          alert(data.message || '网速测试失败');
        }
      } catch (error) {
        console.error('解析进度数据失败:', error);
      }
    };
    
    eventSource.onerror = (error) => {
      console.error('EventSource错误:', error);
      setSpeedTestProgress({ 
        isRunning: false, 
        stage: '测试失败', 
        progress: 0, 
        downloadProgress: 0,
        uploadProgress: 0,
        result: null 
      });
      alert('网速测试失败');
      eventSource.close();
    };
  };

  const fetchHistoryData = async (hours = 24) => {
    try {
      const response = await axios.get(`${API_BASE_URL}/history?hours=${hours}`, {
        headers: { Authorization: `Bearer ${token}` }
      });
      setHistoryData(response.data.data || []);
      setHistoryStats(response.data.statistics || {});
    } catch (error) {
      console.error('获取历史数据失败:', error);
    }
  };

  const fetchThreshold = async () => {
    try {
      const response = await axios.get(`${API_BASE_URL}/settings/threshold`, {
        headers: { Authorization: `Bearer ${token}` }
      });
      // 获取所有三个阈值
      const interfaceThreshold = response.data.interface_threshold || response.data.threshold || 85;
      const downloadRatio = response.data.download_ratio_threshold || 80;
      const uploadRatio = response.data.upload_ratio_threshold || 80;
      
      setThreshold(interfaceThreshold);
      setNewThreshold(interfaceThreshold);
      setDownloadRatioThreshold(downloadRatio);
      setNewDownloadRatioThreshold(downloadRatio);
      setUploadRatioThreshold(uploadRatio);
      setNewUploadRatioThreshold(uploadRatio);
    } catch (error) {
      console.error('获取阈值失败:', error);
    }
  };

  const updateThreshold = async () => {
    try {
      const payload = {};
      
      // 只提交变化了的阈值
      if (threshold !== newThreshold) {
        payload.interface_threshold = newThreshold;
      }
      if (downloadRatioThreshold !== newDownloadRatioThreshold) {
        payload.download_ratio_threshold = newDownloadRatioThreshold;
      }
      if (uploadRatioThreshold !== newUploadRatioThreshold) {
        payload.upload_ratio_threshold = newUploadRatioThreshold;
      }
      
      if (Object.keys(payload).length === 0) {
        alert('没有需要更新的阈值');
        return;
      }
      
      await axios.post(`${API_BASE_URL}/settings/threshold`,
        payload,
        { headers: { Authorization: `Bearer ${token}` } }
      );
      
      // 更新成功后更新本地状态
      setThreshold(newThreshold);
      setDownloadRatioThreshold(newDownloadRatioThreshold);
      setUploadRatioThreshold(newUploadRatioThreshold);
      
      alert('阈值已更新成功！');
    } catch (error) {
      alert('更新阈值失败: ' + (error.response?.data?.message || '网络错误'));
    }
  };

  const runPingTest = async () => {
    if (!pingHost) {
      alert('请输入目标主机地址');
      return;
    }
    setIsPinging(true);
    setPingResult(null);
    try {
      const response = await axios.post(`${API_BASE_URL}/ping`,
        { host: pingHost, count: 4 },
        { headers: { Authorization: `Bearer ${token}` } }
      );
      setPingResult(response.data);
    } catch (error) {
      setPingResult({ success: false, error: '请求失败' });
    }
    setIsPinging(false);
  };

  const exportData = async (type, format) => {
    setIsExporting(true);
    try {
      const response = await axios.post(`${API_BASE_URL}/export`,
        { type, format, hours: 24 },
        {
          headers: { Authorization: `Bearer ${token}` },
          responseType: 'blob'
        }
      );
      const url = window.URL.createObjectURL(new Blob([response.data]));
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', `network_export_${type}.${format}`);
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);
      alert('导出成功！');
    } catch (error) {
      console.error('导出错误:', error);
      alert('导出失败');
    }
    setIsExporting(false);
  };

  const generateReport = async () => {
    setIsExporting(true);
    try {
      const response = await axios.get(`${API_BASE_URL}/export/report`, {
        headers: { Authorization: `Bearer ${token}` }
      });
      const reportData = JSON.stringify(response.data, null, 2);
      const blob = new Blob([reportData], { type: 'application/json' });
      const url = window.URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', `network_report_${new Date().toISOString().slice(0, 10)}.json`);
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);
      alert('报告生成成功！');
    } catch (error) {
      alert('生成报告失败');
    }
    setIsExporting(false);
  };

  const fetchTrafficRatio = async () => {
    try {
      const response = await axios.get(`${API_BASE_URL}/traffic-ratio`, {
        headers: { Authorization: `Bearer ${token}` }
      });
      setTrafficRatio(response.data);
    } catch (error) {
      console.error('获取流量比例失败:', error);
    }
  };
    // ========== 生命周期 ==========

  useEffect(() => {
    const savedToken = localStorage.getItem('authToken');
    const savedUser = localStorage.getItem('username');
    if (savedToken && savedUser) {
      setToken(savedToken);
      setCurrentUser(savedUser);
      setIsLoggedIn(true);
    }
  }, []);

  useEffect(() => {
    if (! isLoggedIn || !token) return;

    fetchTrafficData();
    fetchDevices();
    fetchAlerts();
    fetchThreshold();
    fetchHistoryData(24);
    fetchTrafficRatio();

    const interval = setInterval(() => {
      fetchTrafficData();
      fetchDevices();
      fetchAlerts();
      fetchTrafficRatio();
    }, 5000);

    return () => clearInterval(interval);
  }, [isLoggedIn, token]);

  useEffect(() => {
    if (isLoggedIn && token && activeTab === 'history') {
      fetchHistoryData(historyHours);
    }
  }, [historyHours, activeTab]);

  // ========== 登录界面 ==========
  if (!isLoggedIn) {
    return (
      <div className="login-container">
        <div className="login-card">
          <div className="login-header">
            <div className="login-icon">
              <Wifi size={32} />
            </div>
            <h1 className="login-title">网络监测系统</h1>
            <p className="login-subtitle">
              {isRegisterMode ? '创建新账号' : '请登录以访问仪表板'}
            </p>
          </div>

          <div className="login-form">
            <div className="form-group">
              <label className="form-label">
                用户名 <span className="required">*</span>
              </label>
              <input
                type="text"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                className="form-input"
                placeholder="输入用户名"
              />
            </div>

            {isRegisterMode && (
              <div className="form-group">
                <label className="form-label">邮箱（可选）</label>
                <input
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="form-input"
                  placeholder="输入邮箱地址"
                />
              </div>
            )}

            <div className="form-group">
              <label className="form-label">
                密码 <span className="required">*</span>
              </label>
              <input
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
         
                onKeyPress={(e) => e.key === 'Enter' && ! isRegisterMode && handleLogin()}
                className="form-input"
                placeholder={isRegisterMode ? "至少6位密码" : "输入密码"}
              />
            </div>

            {isRegisterMode && (
              <div className="form-group">
                <label className="form-label">
                  确认密码 <span className="required">*</span>
                </label>
                <input
                  type="password"
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  className="form-input"
                  placeholder="再次输入密码"
                />
              </div>
            )}

            <button
              onClick={isRegisterMode ? handleRegister : handleLogin}
              className="btn-primary"
            >
              {isRegisterMode ? '注册账号' : '登录系统'}
            </button>

            <div className="login-footer">
              <button
                onClick={() => {
                  setIsRegisterMode(! isRegisterMode);
                  setPassword('');
                  setConfirmPassword('');
                  setEmail('');
                }}
                className="btn-link"
              >
                {isRegisterMode ? '已有账号？去登录' : '没有账号？立即注册'}
              </button>
            </div>
          </div>
        </div>
      </div>
    );
  }
    // ========== 主界面 ==========
  return (
    <div className="main-container">
      {/* 顶部导航 */}
      <header className="header">
        <div className="header-content">
          <div className="header-left">
            <Wifi size={32} />
            <h1 className="header-title">网络监测系统</h1>
          </div>
          <div className="header-right">
            <span className="user-name">欢迎, {currentUser}</span>
            <button onClick={handleLogout} className="btn-logout">登出</button>
          </div>
        </div>
      </header>

      {/* Tab导航 */}
      <div className="tab-container">
        <div className="tab-nav">
          <button
            onClick={() => setActiveTab('dashboard')}
            className={`tab-btn ${activeTab === 'dashboard' ? 'active' : ''}`}
          >
            <Activity size={18} />
            <span>仪表板</span>
          </button>
          <button
            onClick={() => setActiveTab('capture')}
            className={`tab-btn ${activeTab === 'capture' ? 'active' : ''}`}
          >
            <Layers size={18} />
            <span>抓包分析</span>
          </button>
          <button
            onClick={() => setActiveTab('history')}
            className={`tab-btn ${activeTab === 'history' ? 'active' : ''}`}
          >
            <History size={18} />
            <span>历史报告</span>
          </button>
          <button
            onClick={() => setActiveTab('tools')}
            className={`tab-btn ${activeTab === 'tools' ? 'active' : ''}`}
          >
            <Globe size={18} />
            <span>网络工具</span>
          </button>
          <button
            onClick={() => setActiveTab('settings')}
            className={`tab-btn ${activeTab === 'settings' ? 'active' : ''}`}
          >
            <Settings size={18} />
            <span>设置</span>
          </button>
        </div>
      </div>

      <div className="content">
        {/* ========== 仪表板Tab ========== */}
        {activeTab === 'dashboard' && (
          <>
            {/* 指标卡片 */}
            <div className="metrics-grid">
              <div className="metric-card">
                <div className="metric-info">
                  <span className="metric-label">下载速度</span>
                  <span className="metric-value green">{currentSpeed.download} Mbps</span>
                </div>
                <Download size={32} className="metric-icon green" />
              </div>
              <div className="metric-card">
                <div className="metric-info">
                  <span className="metric-label">上传速度</span>
                  <span className="metric-value blue">{currentSpeed.upload} Mbps</span>
                </div>
                <Upload size={32} className="metric-icon blue" />
              </div>
              <div className="metric-card">
                <div className="metric-info">
                  <span className="metric-label">在线设备</span>
                  <span className="metric-value purple">{devices.filter(d => d.status === 'online').length}</span>
                </div>
                <Server size={32} className="metric-icon purple" />
              </div>
              <div className="metric-card">
                <div className="metric-info">
                  <span className="metric-label">活动预警</span>
                  <span className="metric-value orange">{alerts.length}</span>
                </div>
                <AlertTriangle size={32} className="metric-icon orange" />
              </div>
            </div>

            {/* 网络负载（流量占峰值比例） */}
            {trafficRatio && !trafficRatio.need_speedtest && (
              <div className="card">
                <h2 className="card-title">📊 网络负载 (流量占峰值速率比例)</h2>
                <div className="traffic-ratio-container">
                  <div className="traffic-ratio-item">
                    <div className="traffic-ratio-header">
                      <Download size={20} className="traffic-ratio-icon green" />
                      <span className="traffic-ratio-label">下行负载</span>
                      <span className={`traffic-ratio-value ${trafficRatio.download_ratio > downloadRatioThreshold ? 'danger' : trafficRatio.download_ratio > downloadRatioThreshold * 0.75 ? 'warning' : 'normal'}`}>
                        {trafficRatio.download_ratio.toFixed(1)}%
                      </span>
                    </div>
                    <div className="progress-bar-container">
                      <div 
                        className={`progress-bar ${trafficRatio.download_ratio > downloadRatioThreshold ? 'danger-bar' : trafficRatio.download_ratio > downloadRatioThreshold * 0.75 ? 'warning-bar' : 'download-bar'}`}
                        style={{ width: `${Math.min(trafficRatio.download_ratio, 100)}%` }}
                      ></div>
                    </div>
                    <div className="traffic-ratio-detail">
                      <span>当前: {trafficRatio.current_download.toFixed(2)} Mbps</span>
                      <span>峰值: {trafficRatio.peak_download.toFixed(2)} Mbps</span>
                    </div>
                  </div>

                  <div className="traffic-ratio-item">
                    <div className="traffic-ratio-header">
                      <Upload size={20} className="traffic-ratio-icon blue" />
                      <span className="traffic-ratio-label">上行负载</span>
                      <span className={`traffic-ratio-value ${trafficRatio.upload_ratio > uploadRatioThreshold ? 'danger' : trafficRatio.upload_ratio > uploadRatioThreshold * 0.75 ? 'warning' : 'normal'}`}>
                        {trafficRatio.upload_ratio.toFixed(1)}%
                      </span>
                    </div>
                    <div className="progress-bar-container">
                      <div 
                        className={`progress-bar ${trafficRatio.upload_ratio > uploadRatioThreshold ? 'danger-bar' : trafficRatio.upload_ratio > uploadRatioThreshold * 0.75 ? 'warning-bar' : 'upload-bar'}`}
                        style={{ width: `${Math.min(trafficRatio.upload_ratio, 100)}%` }}
                      ></div>
                    </div>
                    <div className="traffic-ratio-detail">
                      <span>当前: {trafficRatio.current_upload.toFixed(2)} Mbps</span>
                      <span>峰值: {trafficRatio.peak_upload.toFixed(2)} Mbps</span>
                    </div>
                  </div>

                  <div className="traffic-ratio-footer">
                    <Clock size={16} />
                    <span>峰值测速时间: {trafficRatio.peak_time || '未知'}</span>
                  </div>
                </div>
              </div>
            )}

            {trafficRatio && trafficRatio.need_speedtest && (
              <div className="card">
                <h2 className="card-title">⚠️ 需要进行网速测试</h2>
                <div className="speedtest-prompt">
                  <AlertTriangle size={48} className="speedtest-prompt-icon" />
                  <p className="speedtest-prompt-text">一小时内未进行网速测试，无法计算网络负载比例</p>
                  <button onClick={runSpeedTest} className="btn btn-blue" disabled={speedTestProgress.isRunning}>
                    <Activity size={16} />
                    <span>{speedTestProgress.isRunning ? '测试中...' : '立即测速'}</span>
                  </button>
                </div>
              </div>
            )}

            {/* 实时流量图 */}
            <div className="card">
              <div className="card-header">
                <h2 className="card-title">📈 实时流量监控</h2>
                <button 
                  onClick={runSpeedTest} 
                  className="btn btn-blue"
                  disabled={speedTestProgress.isRunning}
                >
                  <Activity size={16} />
                  <span>{speedTestProgress.isRunning ? '测试中...' : '网速测试'}</span>
                </button>
              </div>
              
              {/* 网速测试进度条 */}
              {speedTestProgress.isRunning && (
                <div className="speed-test-progress">
                  <div className="progress-info">
                    <span className="progress-stage">{speedTestProgress.stage}</span>
                    <span className="progress-percent">{speedTestProgress.progress}%</span>
                  </div>
                  
                  {/* 下载进度条 */}
                  <div className="speed-progress-item">
                    <div className="speed-progress-header">
                      <Download size={16} className="speed-progress-icon green" />
                      <span className="speed-progress-label">下载速度测试</span>
                      <span className="speed-progress-value">{speedTestProgress.downloadProgress}%</span>
                    </div>
                    <div className="progress-bar-container">
                      <div 
                        className="progress-bar download-bar" 
                        style={{ width: `${speedTestProgress.downloadProgress}%` }}
                      ></div>
                    </div>
                  </div>
                  
                  {/* 上传进度条 */}
                  <div className="speed-progress-item">
                    <div className="speed-progress-header">
                      <Upload size={16} className="speed-progress-icon blue" />
                      <span className="speed-progress-label">上传速度测试</span>
                      <span className="speed-progress-value">{speedTestProgress.uploadProgress}%</span>
                    </div>
                    <div className="progress-bar-container">
                      <div 
                        className="progress-bar upload-bar" 
                        style={{ width: `${speedTestProgress.uploadProgress}%` }}
                      ></div>
                    </div>
                  </div>
                </div>
              )}
              
              {/* 网速测试结果 */}
              {speedTestProgress.result && (
                <div className="speed-test-result">
                  <div className="result-item">
                    <Download size={20} className="result-icon green" />
                    <span className="result-label">下载速度:</span>
                    <span className="result-value green">{speedTestProgress.result.download} Mbps</span>
                  </div>
                  <div className="result-item">
                    <Upload size={20} className="result-icon blue" />
                    <span className="result-label">上传速度:</span>
                    <span className="result-value blue">{speedTestProgress.result.upload} Mbps</span>
                  </div>
                  <div className="result-item">
                    <Clock size={20} className="result-icon orange" />
                    <span className="result-label">延迟:</span>
                    <span className="result-value">{speedTestProgress.result.ping} ms</span>
                  </div>
                  <div className="result-item">
                    <Activity size={20} className="result-icon purple" />
                    <span className="result-label">抖动:</span>
                    <span className="result-value">{speedTestProgress.result.jitter} ms</span>
                  </div>
                </div>
              )}
              
              {trafficData.length > 0 ?  (
                <div className="chart-container">
                  <ResponsiveContainer width="100%" height={300}>
                    <LineChart data={trafficData}>
                      <CartesianGrid strokeDasharray="3 3" />
                      <XAxis dataKey="timestamp" />
                      <YAxis domain={[0, 'auto']} />
                      <Tooltip />
                      <Legend />
                      <Line type="monotone" dataKey="download" stroke="#10b981" strokeWidth={2} name="下载 (Mbps)" dot={false} />
                      <Line type="monotone" dataKey="upload" stroke="#3b82f6" strokeWidth={2} name="上传 (Mbps)" dot={false} />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <div className="chart-placeholder">
                  <p>正在加载流量数据...</p>
                </div>
              )}
            </div>


            {/* 设备负载 */}
            <div className="card">
              <h2 className="card-title">📊 设备负载状态</h2>
              {devices.length > 0 ? (
                <ResponsiveContainer width="100%" height={300}>
                  <BarChart data={devices}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis dataKey="name" />
                    <YAxis domain={[0, 100]} />
                    <Tooltip formatter={(value) => [`${value}%`, '负载']} />
                    <Bar dataKey="load" fill="#6366f1" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              ) : (
                <div className="chart-placeholder">
                  <p>暂无设备数据</p>
                </div>
              )}
            </div>

            {/* 设备列表和预警 */}
            <div className="two-column-grid">
              <div className="card">
                <h2 className="card-title">🖥️ 网络设备列表</h2>
                <div className="device-list">
                  {devices.map(device => (
                    <div key={device.id} className="device-item">
                      <div className="device-item-left">
                        <div className={`device-status ${device.status}`}></div>
                        <div>
                          <div className="device-name">{device.name}</div>
                          <div className="device-ip">{device.ip}</div>
                        </div>
                      </div>
                      <div className={`device-load ${device.load > threshold ? 'danger' : device.load > threshold * 0.75 ? 'warning' : 'normal'}`}>
                        {device.load.toFixed(0)}% 负载
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              <div className="card">
                <h2 className="card-title">⚠️ 系统预警（网卡阈值: {threshold}%）</h2>
                <div className="alert-list">
                  {alerts.length > 0 ? (
                    alerts.map(alert => (
                      <div key={alert.id} className={`alert-item ${alert.type}`}>
                        <div className="alert-content">
                          <AlertTriangle size={20} className={`alert-icon ${alert.type}`} />
                          <div>
                            <div className="alert-device">{alert.device}</div>
                            <div className="alert-message">{alert.message}</div>
                            <div className="alert-time">🕐 {alert.time}</div>
                          </div>
                        </div>
                      </div>
                    ))
                  ) : (
                    <div className="status-ok">
                      <div className="status-ok-content">
                        <svg className="status-ok-icon" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                          <path d="M22 11.08V12a10 10 0 1 1-5.93-9.14" />
                          <polyline points="22 4 12 14.01 9 11.01" />
                        </svg>
                        <div>
                          <div className="status-ok-title">系统运行正常</div>
                          <div className="status-ok-message">所有设备负载均在正常范围内</div>
                          <div className="status-ok-note">💚 暂无预警信息</div>
                        </div>
                      </div>
                    </div>
                  )}
                </div>
              </div>
            </div>
          </>
        )}

        {/* ========== 历史报告Tab ========== */}
        {activeTab === 'history' && (
          <div className="card">
            <div className="history-header">
              <h2 className="card-title">📊 历史流量报告</h2>
              <div className="history-controls">
                <select
                  value={historyHours}
                  onChange={(e) => setHistoryHours(Number(e.target.value))}
                  className="select-input"
                >
                  <option value={1}>最近1小时</option>
                  <option value={6}>最近6小时</option>
                  <option value={12}>最近12小时</option>
                  <option value={24}>最近24小时</option>
                  <option value={48}>最近48小时</option>
                  <option value={168}>最近7天</option>
                </select>
                <button onClick={() => fetchHistoryData(historyHours)} className="btn btn-blue">
                  <RefreshCw size={16} />
                  <span>刷新</span>
                </button>
              </div>
            </div>

            <div className="stats-grid">
              <div className="stat-card green">
                <div className="stat-label">平均下载</div>
                <div className="stat-value">{historyStats.avg_download || 0} Mbps</div>
              </div>
              <div className="stat-card blue">
                <div className="stat-label">平均上传</div>
                <div className="stat-value">{historyStats.avg_upload || 0} Mbps</div>
              </div>
              <div className="stat-card purple">
                <div className="stat-label">峰值下载</div>
                <div className="stat-value">{historyStats.max_download || 0} Mbps</div>
              </div>
              <div className="stat-card orange">
                <div className="stat-label">峰值上传</div>
                <div className="stat-value">{historyStats.max_upload || 0} Mbps</div>
              </div>
            </div>

            {historyData.length > 0 ? (
              <ResponsiveContainer width="100%" height={400}>
                <AreaChart data={historyData.slice().reverse()}>
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis dataKey="timestamp" tick={{ fontSize: 12 }} />
                  <YAxis />
                  <Tooltip />
                  <Legend />
                  <Area type="monotone" dataKey="download" stroke="#10b981" fill="rgba(16, 185, 129, 0.2)" strokeWidth={2} name="下载 (Mbps)" />
                  <Area type="monotone" dataKey="upload" stroke="#3b82f6" fill="rgba(59, 130, 246, 0.2)" strokeWidth={2} name="上传 (Mbps)" />
                </AreaChart>
              </ResponsiveContainer>
            ) : (
              <div className="chart-placeholder">
                <div style={{ textAlign: 'center' }}>
                  <Clock size={48} style={{ opacity: 0.5, marginBottom: 16 }} />
                  <p>暂无历史数据</p>
                </div>
              </div>
            )}
            <div className="history-count">共 {historyData.length} 条记录</div>
          </div>
        )}

        {/* ========== 网络工具Tab ========== */}
        {activeTab === 'tools' && (
          <div className="tools-grid">
            {/* Ping测试 */}
            <div className="card">
              <h2 className="card-title">🌐 网络连通性测试 (Ping)</h2>
              <div className="ping-form">
                <div className="form-group">
                  <label className="form-label">目标主机</label>
                  <div className="ping-input-group">
                    <input
                      type="text"
                      value={pingHost}
                      onChange={(e) => setPingHost(e.target.value)}
                      className="ping-input"
                      placeholder="IP或域名，如 8.8.8.8"
                    />
                    <button
                      onClick={runPingTest}
                      disabled={isPinging}
                      className="btn btn-blue"
                    >
                      {isPinging ? (
                        <>
                          <RefreshCw size={16} className="spin" />
                          <span>测试中...</span>
                        </>
                      ) : (
                        <>
                          <Radio size={16} />
                          <span>Ping</span>
                        </>
                      )}
                    </button>
                  </div>
                </div>

                <div className="quick-hosts">
                  <span className="quick-label">快捷:</span>
                  {['8.8.8.8', '114.114.114.114', 'baidu.com', 'qq.com'].map(host => (
                    <button
                      key={host}
                      onClick={() => setPingHost(host)}
                      className="quick-btn"
                    >
                      {host}
                    </button>
                  ))}
                </div>

                {pingResult && (
                  <div className={`ping-result ${pingResult.success ? 'success' : 'fail'}`}>
                    {pingResult.success ? (
                      <>
                        <div className="ping-status">
                          <div className="ping-dot success"></div>
                          <span className="ping-status-text success">连接成功</span>
                        </div>
                        <div className="ping-details">
                          <div>
                            <div className="ping-detail-label">目标主机</div>
                            <div className="ping-detail-value">{pingResult.host}</div>
                          </div>
                          <div>
                            <div className="ping-detail-label">丢包率</div>
                            <div className="ping-detail-value">{pingResult.packet_loss}%</div>
                          </div>
                          <div>
                            <div className="ping-detail-label">最小延迟</div>
                            <div className="ping-detail-value">{pingResult.min_rtt} ms</div>
                          </div>
                          <div>
                            <div className="ping-detail-label">最大延迟</div>
                            <div className="ping-detail-value">{pingResult.max_rtt} ms</div>
                          </div>
                          <div>
                            <div className="ping-detail-label">平均延迟</div>
                            <div className="ping-detail-value highlight">{pingResult.avg_rtt} ms</div>
                          </div>
                          <div>
                            <div className="ping-detail-label">收包数</div>
                            <div className="ping-detail-value">{pingResult.packets_received}/{pingResult.packets_sent}</div>
                          </div>
                        </div>
                      </>
                    ) : (
                      <div className="ping-status">
                        <div className="ping-dot fail"></div>
                        <span className="ping-status-text fail">连接失败: {pingResult.error || '目标不可达'}</span>
                      </div>
                    )}
                  </div>
                )}
              </div>
            </div>

            {/* 数据导出 */}
            <div className="card">
              <h2 className="card-title">📥 数据导出</h2>
              <p style={{ color: '#6b7280', fontSize: 14, marginBottom: 16 }}>导出监控数据用于分析或备份</p>

              <div className="export-grid">
                <button onClick={() => exportData('traffic', 'json')} disabled={isExporting} className="export-btn btn-green">
                  <FileDown size={18} />
                  <span>流量 (JSON)</span>
                </button>
                <button onClick={() => exportData('traffic', 'csv')} disabled={isExporting} className="export-btn btn-green">
                  <FileText size={18} />
                  <span>流量 (CSV)</span>
                </button>
                <button onClick={() => exportData('devices', 'json')} disabled={isExporting} className="export-btn btn-blue">
                  <Server size={18} />
                  <span>设备 (JSON)</span>
                </button>
                <button onClick={() => exportData('packets', 'json')} disabled={isExporting} className="export-btn btn-purple">
                  <Activity size={18} />
                  <span>数据包 (JSON)</span>
                </button>
              </div>

              <hr className="export-divider" />

              <button onClick={() => exportData('all', 'json')} disabled={isExporting} className="export-btn btn-gray export-btn-full">
                <FileDown size={18} />
                <span>导出全部数据</span>
              </button>

              <button onClick={generateReport} disabled={isExporting} className="export-btn btn-blue export-btn-full" style={{ marginTop: 12 }}>
                {isExporting ? (
                  <>
                    <RefreshCw size={18} className="spin" />
                    <span>处理中...</span>
                  </>
                ) : (
                  <>
                    <TrendingUp size={18} />
                    <span>生成综合报告</span>
                  </>
                )}
              </button>
            </div>
          </div>
        )}
                
        {/* ========== 设置Tab ========== */}
        {activeTab === 'settings' && (
          <div className="settings-container">
            <div className="card">
              <h2 className="card-title">⚙️ 系统设置</h2>

              {/* 网卡吞吐量占比阈值 */}
              <div className="settings-section">
                <label className="settings-label">网卡吞吐量占比阈值</label>
                <p className="settings-desc">当网卡吞吐量占总吞吐量的比例超过此阈值时，系统将生成预警通知</p>

                <div className="threshold-control">
                  <input
                    type="range"
                    min="0"
                    max="100"
                    value={newThreshold}
                    onChange={(e) => setNewThreshold(Number(e.target.value))}
                    className="threshold-slider"
                  />
                  <div className="threshold-input-group">
                    <input
                      type="number"
                      min="0"
                      max="100"
                      value={newThreshold}
                      onChange={(e) => setNewThreshold(Number(e.target.value))}
                      className="threshold-input"
                    />
                    <span>%</span>
                  </div>
                </div>

                <div className="threshold-preview">
                  <div className="threshold-bar"></div>
                  <div className="threshold-marker" style={{ left: `${newThreshold}%` }}></div>
                  <div className="threshold-labels">
                    <span>0%</span>
                    <span>50%</span>
                    <span>100%</span>
                  </div>
                </div>

                {threshold !== newThreshold && (
                  <div className="threshold-change">
                    当前阈值: <strong>{threshold}%</strong> → 新阈值: <strong>{newThreshold}%</strong>
                  </div>
                )}
              </div>

              {/* 下行流量占峰值比例阈值 */}
              <div className="settings-section" style={{ marginTop: 24 }}>
                <label className="settings-label">下行流量占峰值比例阈值</label>
                <p className="settings-desc">当当前下行流量占峰值网速的比例超过此阈值时，系统将生成预警通知</p>

                <div className="threshold-control">
                  <input
                    type="range"
                    min="0"
                    max="100"
                    value={newDownloadRatioThreshold}
                    onChange={(e) => setNewDownloadRatioThreshold(Number(e.target.value))}
                    className="threshold-slider"
                  />
                  <div className="threshold-input-group">
                    <input
                      type="number"
                      min="0"
                      max="100"
                      value={newDownloadRatioThreshold}
                      onChange={(e) => setNewDownloadRatioThreshold(Number(e.target.value))}
                      className="threshold-input"
                    />
                    <span>%</span>
                  </div>
                </div>

                <div className="threshold-preview">
                  <div className="threshold-bar"></div>
                  <div className="threshold-marker" style={{ left: `${newDownloadRatioThreshold}%` }}></div>
                  <div className="threshold-labels">
                    <span>0%</span>
                    <span>50%</span>
                    <span>100%</span>
                  </div>
                </div>

                {downloadRatioThreshold !== newDownloadRatioThreshold && (
                  <div className="threshold-change">
                    当前阈值: <strong>{downloadRatioThreshold}%</strong> → 新阈值: <strong>{newDownloadRatioThreshold}%</strong>
                  </div>
                )}
              </div>

              {/* 上行流量占峰值比例阈值 */}
              <div className="settings-section" style={{ marginTop: 24 }}>
                <label className="settings-label">上行流量占峰值比例阈值</label>
                <p className="settings-desc">当当前上行流量占峰值网速的比例超过此阈值时，系统将生成预警通知</p>

                <div className="threshold-control">
                  <input
                    type="range"
                    min="0"
                    max="100"
                    value={newUploadRatioThreshold}
                    onChange={(e) => setNewUploadRatioThreshold(Number(e.target.value))}
                    className="threshold-slider"
                  />
                  <div className="threshold-input-group">
                    <input
                      type="number"
                      min="0"
                      max="100"
                      value={newUploadRatioThreshold}
                      onChange={(e) => setNewUploadRatioThreshold(Number(e.target.value))}
                      className="threshold-input"
                    />
                    <span>%</span>
                  </div>
                </div>

                <div className="threshold-preview">
                  <div className="threshold-bar"></div>
                  <div className="threshold-marker" style={{ left: `${newUploadRatioThreshold}%` }}></div>
                  <div className="threshold-labels">
                    <span>0%</span>
                    <span>50%</span>
                    <span>100%</span>
                  </div>
                </div>

                {uploadRatioThreshold !== newUploadRatioThreshold && (
                  <div className="threshold-change">
                    当前阈值: <strong>{uploadRatioThreshold}%</strong> → 新阈值: <strong>{newUploadRatioThreshold}%</strong>
                  </div>
                )}
              </div>

              {/* 保存按钮 */}
              <button
                onClick={updateThreshold}
                disabled={threshold === newThreshold && downloadRatioThreshold === newDownloadRatioThreshold && uploadRatioThreshold === newUploadRatioThreshold}
                className="btn btn-blue"
                style={{ marginTop: 24 }}
              >
                保存所有设置
              </button>

              <div className="system-info">
                <h3 className="system-info-title">系统信息</h3>
                <div className="system-info-list">
                  <div className="system-info-item">
                    <span className="system-info-label">当前用户</span>
                    <span className="system-info-value">{currentUser}</span>
                  </div>
                  <div className="system-info-item">
                    <span className="system-info-label">数据更新间隔</span>
                    <span className="system-info-value">5 秒</span>
                  </div>
                  <div className="system-info-item">
                    <span className="system-info-label">网卡吞吐量占比阈值</span>
                    <span className="system-info-value">{threshold}%</span>
                  </div>
                  <div className="system-info-item">
                    <span className="system-info-label">下行流量比例阈值</span>
                    <span className="system-info-value">{downloadRatioThreshold}%</span>
                  </div>
                  <div className="system-info-item">
                    <span className="system-info-label">上行流量比例阈值</span>
                    <span className="system-info-value">{uploadRatioThreshold}%</span>
                  </div>
                  <div className="system-info-item">
                    <span className="system-info-label">在线设备数</span>
                    <span className="system-info-value">{devices.filter(d => d.status === 'online').length}</span>
                  </div>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* ========== 抓包分析Tab ========== */}
        {activeTab === 'capture' && (
          <PacketCapture token={token} />
        )}

      </div>
    </div>
  );
};

export default NetworkMonitor;