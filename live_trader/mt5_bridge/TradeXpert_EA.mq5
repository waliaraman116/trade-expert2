//+------------------------------------------------------------------+
//|                                              TradeXpert_EA.mq5    |
//|                         TradeXpert AI Trading Bridge              |
//|                     TCP Server for Python Connection              |
//+------------------------------------------------------------------+
#property copyright "TradeXpert"
#property version   "1.00"
#property description "Bridge EA - connects Python trader to MT5"

#include <Trade\Trade.mqh>

input int    ServerPort = 5555;          // TCP Port
input int    MaxConnections = 1;         // Max clients
input string AllowedSymbols = "";        // Blank = all symbols allowed

// Server socket
int serverSocket = INVALID_HANDLE;
int clientSocket = INVALID_HANDLE;
CTrade trade;

//+------------------------------------------------------------------+
int OnInit()
{
   // Create server socket
   serverSocket = SocketCreate();
   if(serverSocket == INVALID_HANDLE)
   {
      Print("ERROR: Failed to create socket: ", GetLastError());
      return INIT_FAILED;
   }
   
   if(!SocketBind(serverSocket, "0.0.0.0", ServerPort))
   {
      Print("ERROR: Failed to bind socket on port ", ServerPort, ": ", GetLastError());
      SocketClose(serverSocket);
      return INIT_FAILED;
   }
   
   if(!SocketListen(serverSocket, MaxConnections))
   {
      Print("ERROR: Failed to listen: ", GetLastError());
      SocketClose(serverSocket);
      return INIT_FAILED;
   }
   
   Print("TradeXpert Bridge started on port ", ServerPort);
   Print("Waiting for Python trader connection...");
   
   EventSetMillisecondTimer(100); // Check for connections every 100ms
   return INIT_SUCCEEDED;
}

//+------------------------------------------------------------------+
void OnDeinit(const int reason)
{
   if(clientSocket != INVALID_HANDLE) SocketClose(clientSocket);
   if(serverSocket != INVALID_HANDLE) SocketClose(serverSocket);
   EventKillTimer();
   Print("TradeXpert Bridge stopped");
}

//+------------------------------------------------------------------+
void OnTimer()
{
   // Accept new connections
   if(clientSocket == INVALID_HANDLE)
   {
      clientSocket = SocketAccept(serverSocket, 10);
      if(clientSocket != INVALID_HANDLE)
         Print("Python trader connected!");
   }
   
   if(clientSocket == INVALID_HANDLE) return;
   
   // Read incoming commands
   string received = "";
   if(SocketIsReadable(clientSocket) > 0)
   {
      char buffer[];
      int len = SocketRead(clientSocket, buffer, 4096, 50);
      if(len > 0)
      {
         received = CharArrayToString(buffer, 0, len);
         ProcessCommand(received);
      }
      else if(len < 0)
      {
         // Client disconnected
         Print("Python trader disconnected");
         SocketClose(clientSocket);
         clientSocket = INVALID_HANDLE;
      }
   }
}

//+------------------------------------------------------------------+
void ProcessCommand(string cmd)
{
   // Parse JSON command (simple parser for our protocol)
   string response = "";
   
   if(StringFind(cmd, "\"ping\"") >= 0)
   {
      response = "{\"status\":\"ok\"}\n";
   }
   else if(StringFind(cmd, "\"get_account\"") >= 0)
   {
      response = GetAccountJSON();
   }
   else if(StringFind(cmd, "\"get_positions\"") >= 0)
   {
      response = GetPositionsJSON();
   }
   else if(StringFind(cmd, "\"get_bars\"") >= 0)
   {
      string symbol = ExtractString(cmd, "symbol");
      string tf = ExtractString(cmd, "timeframe");
      int count = (int)ExtractNumber(cmd, "count");
      response = GetBarsJSON(symbol, tf, count);
   }
   else if(StringFind(cmd, "\"get_tick\"") >= 0)
   {
      string symbol = ExtractString(cmd, "symbol");
      response = GetTickJSON(symbol);
   }
   else if(StringFind(cmd, "\"place_order\"") >= 0)
   {
      string symbol = ExtractString(cmd, "symbol");
      int type = (int)ExtractNumber(cmd, "type");
      double volume = ExtractNumber(cmd, "volume");
      double sl = ExtractNumber(cmd, "sl");
      double tp = ExtractNumber(cmd, "tp");
      string comment = ExtractString(cmd, "comment");
      response = PlaceOrderJSON(symbol, type, volume, sl, tp, comment);
   }
   else if(StringFind(cmd, "\"close_position\"") >= 0)
   {
      ulong ticket = (ulong)ExtractNumber(cmd, "ticket");
      response = ClosePositionJSON(ticket);
   }
   else if(StringFind(cmd, "\"close_all\"") >= 0)
   {
      response = CloseAllJSON();
   }
   else if(StringFind(cmd, "\"modify_position\"") >= 0)
   {
      ulong ticket = (ulong)ExtractNumber(cmd, "ticket");
      double sl = ExtractNumber(cmd, "sl");
      double tp = ExtractNumber(cmd, "tp");
      response = ModifyPositionJSON(ticket, sl, tp);
   }
   else if(StringFind(cmd, "\"get_symbol_info\"") >= 0)
   {
      string symbol = ExtractString(cmd, "symbol");
      response = GetSymbolInfoJSON(symbol);
   }
   else
   {
      response = "{\"error\":\"unknown_command\"}\n";
   }
   
   // Send response
   if(response != "" && clientSocket != INVALID_HANDLE)
   {
      char data[];
      StringToCharArray(response, data, 0, StringLen(response));
      SocketSend(clientSocket, data, ArraySize(data));
   }
}

//+------------------------------------------------------------------+
string GetAccountJSON()
{
   return StringFormat(
      "{\"login\":%d,\"balance\":%.2f,\"equity\":%.2f,\"margin\":%.2f,"
      "\"free_margin\":%.2f,\"leverage\":%d,\"currency\":\"%s\","
      "\"server\":\"%s\",\"profit\":%.2f}\n",
      AccountInfoInteger(ACCOUNT_LOGIN),
      AccountInfoDouble(ACCOUNT_BALANCE),
      AccountInfoDouble(ACCOUNT_EQUITY),
      AccountInfoDouble(ACCOUNT_MARGIN),
      AccountInfoDouble(ACCOUNT_MARGIN_FREE),
      AccountInfoInteger(ACCOUNT_LEVERAGE),
      AccountInfoString(ACCOUNT_CURRENCY),
      AccountInfoString(ACCOUNT_SERVER),
      AccountInfoDouble(ACCOUNT_PROFIT)
   );
}

//+------------------------------------------------------------------+
string GetPositionsJSON()
{
   string result = "{\"positions\":[";
   int total = PositionsTotal();
   
   for(int i = 0; i < total; i++)
   {
      ulong ticket = PositionGetTicket(i);
      if(ticket > 0)
      {
         if(i > 0) result += ",";
         result += StringFormat(
            "{\"ticket\":%d,\"symbol\":\"%s\",\"type\":%d,\"volume\":%.4f,"
            "\"open_price\":%.5f,\"current_price\":%.5f,\"sl\":%.5f,"
            "\"tp\":%.5f,\"profit\":%.2f,\"swap\":%.2f,\"comment\":\"%s\"}",
            ticket,
            PositionGetString(POSITION_SYMBOL),
            PositionGetInteger(POSITION_TYPE),
            PositionGetDouble(POSITION_VOLUME),
            PositionGetDouble(POSITION_PRICE_OPEN),
            PositionGetDouble(POSITION_PRICE_CURRENT),
            PositionGetDouble(POSITION_SL),
            PositionGetDouble(POSITION_TP),
            PositionGetDouble(POSITION_PROFIT),
            PositionGetDouble(POSITION_SWAP),
            PositionGetString(POSITION_COMMENT)
         );
      }
   }
   
   result += "]}\n";
   return result;
}

//+------------------------------------------------------------------+
string GetBarsJSON(string symbol, string tf, int count)
{
   ENUM_TIMEFRAMES timeframe = PERIOD_M1;
   if(tf == "M5") timeframe = PERIOD_M5;
   else if(tf == "M15") timeframe = PERIOD_M15;
   else if(tf == "H1") timeframe = PERIOD_H1;
   else if(tf == "H4") timeframe = PERIOD_H4;
   else if(tf == "D1") timeframe = PERIOD_D1;
   
   MqlRates rates[];
   int copied = CopyRates(symbol, timeframe, 0, count, rates);
   
   if(copied <= 0)
      return "{\"error\":\"no_data\",\"bars\":[]}\n";
   
   string result = "{\"bars\":[";
   for(int i = 0; i < copied; i++)
   {
      if(i > 0) result += ",";
      result += StringFormat(
         "{\"time\":%d,\"open\":%.5f,\"high\":%.5f,\"low\":%.5f,\"close\":%.5f,\"volume\":%d}",
         (long)rates[i].time,
         rates[i].open,
         rates[i].high,
         rates[i].low,
         rates[i].close,
         rates[i].tick_volume
      );
   }
   result += "]}\n";
   return result;
}

//+------------------------------------------------------------------+
string GetTickJSON(string symbol)
{
   MqlTick tick;
   if(!SymbolInfoTick(symbol, tick))
      return "{\"error\":\"no_tick\"}\n";
   
   return StringFormat(
      "{\"bid\":%.5f,\"ask\":%.5f,\"last\":%.5f,\"spread\":%d,\"time\":%d}\n",
      tick.bid, tick.ask, tick.last,
      (int)SymbolInfoInteger(symbol, SYMBOL_SPREAD),
      (long)tick.time
   );
}

//+------------------------------------------------------------------+
string PlaceOrderJSON(string symbol, int type, double volume, double sl, double tp, string comment)
{
   trade.SetExpertMagicNumber(123456);
   trade.SetDeviationInPoints(20);
   
   bool success = false;
   if(type == 0) // BUY
      success = trade.Buy(volume, symbol, 0, sl, tp, comment);
   else // SELL
      success = trade.Sell(volume, symbol, 0, sl, tp, comment);
   
   if(success)
   {
      return StringFormat(
         "{\"success\":true,\"ticket\":%d,\"message\":\"Order placed\",\"price\":%.5f,\"volume\":%.4f}\n",
         trade.ResultOrder(), trade.ResultPrice(), trade.ResultVolume()
      );
   }
   else
   {
      return StringFormat(
         "{\"success\":false,\"ticket\":0,\"message\":\"%s\",\"price\":0,\"volume\":0}\n",
         trade.ResultComment()
      );
   }
}

//+------------------------------------------------------------------+
string ClosePositionJSON(ulong ticket)
{
   bool success = trade.PositionClose(ticket, 20);
   return StringFormat("{\"success\":%s}\n", success ? "true" : "false");
}

//+------------------------------------------------------------------+
string CloseAllJSON()
{
   int total = PositionsTotal();
   int closed = 0;
   for(int i = total - 1; i >= 0; i--)
   {
      ulong ticket = PositionGetTicket(i);
      if(ticket > 0 && trade.PositionClose(ticket, 20))
         closed++;
   }
   return StringFormat("{\"success\":true,\"closed\":%d}\n", closed);
}

//+------------------------------------------------------------------+
string ModifyPositionJSON(ulong ticket, double sl, double tp)
{
   bool success = trade.PositionModify(ticket, sl, tp);
   return StringFormat("{\"success\":%s}\n", success ? "true" : "false");
}

//+------------------------------------------------------------------+
string GetSymbolInfoJSON(string symbol)
{
   if(!SymbolSelect(symbol, true))
      return "{\"error\":\"symbol_not_found\"}\n";
   
   return StringFormat(
      "{\"symbol\":\"%s\",\"digits\":%d,\"point\":%.10f,\"spread\":%d,"
      "\"lot_min\":%.4f,\"lot_max\":%.2f,\"lot_step\":%.4f,"
      "\"tick_value\":%.5f,\"tick_size\":%.10f,\"swap_long\":%.2f,\"swap_short\":%.2f}\n",
      symbol,
      (int)SymbolInfoInteger(symbol, SYMBOL_DIGITS),
      SymbolInfoDouble(symbol, SYMBOL_POINT),
      (int)SymbolInfoInteger(symbol, SYMBOL_SPREAD),
      SymbolInfoDouble(symbol, SYMBOL_VOLUME_MIN),
      SymbolInfoDouble(symbol, SYMBOL_VOLUME_MAX),
      SymbolInfoDouble(symbol, SYMBOL_VOLUME_STEP),
      SymbolInfoDouble(symbol, SYMBOL_TRADE_TICK_VALUE),
      SymbolInfoDouble(symbol, SYMBOL_TRADE_TICK_SIZE),
      SymbolInfoDouble(symbol, SYMBOL_SWAP_LONG),
      SymbolInfoDouble(symbol, SYMBOL_SWAP_SHORT)
   );
}

//+------------------------------------------------------------------+
// Simple JSON field extractors
string ExtractString(string json, string key)
{
   string search = "\"" + key + "\":\"";
   int start = StringFind(json, search);
   if(start < 0) return "";
   start += StringLen(search);
   int end = StringFind(json, "\"", start);
   if(end < 0) return "";
   return StringSubstr(json, start, end - start);
}

double ExtractNumber(string json, string key)
{
   string search = "\"" + key + "\":";
   int start = StringFind(json, search);
   if(start < 0) return 0;
   start += StringLen(search);
   string numStr = "";
   for(int i = start; i < StringLen(json); i++)
   {
      ushort c = StringGetCharacter(json, i);
      if((c >= '0' && c <= '9') || c == '.' || c == '-')
         numStr += CharToString((char)c);
      else
         break;
   }
   return StringToDouble(numStr);
}
//+------------------------------------------------------------------+
