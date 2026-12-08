function simulate_from_xml_multi_combined_v14_shadow_network
% Multi-AP WLAN simulation using positions, power, and channels
% parsed from NetSim XML.
%
% v14: Creates a parallel "shadow" network on a new channel.
%      For every AP/STA, it creates a co-located "DUMMY" AP/STA
%      on the user-defined 'dummyChannel' to simulate interference.
%
% Requires: WLAN Toolbox + Communications Toolbox Wireless Network Simulation Library

clc; clear; close all;

%% 1) User Input for Shadow Network
% !!! IMPORTANT: Update this path to your CSV file !!!
csvFileForChannel = "ucb_all_time_log.csv"; 

try
    fprintf("Reading dummy channel from: %s\n", csvFileForChannel);
    
    % Read the entire CSV file into a table
    channelTable = readtable(csvFileForChannel);
    
    % Check if the required column exists
    if ~ismember('ucb_selected_channel', channelTable.Properties.VariableNames)
        error('The CSV file must contain a column named "ucb_selected_channel".');
    end
    
    % Check if the table is empty
    if isempty(channelTable)
        error('The CSV file is empty.');
    end
    
    % Get the value from the *last row* of the specified column
    dummyChannel = channelTable.ucb_selected_channel(end);
    
    fprintf("Successfully read dummyChannel = %d from the last row of the CSV.\n", dummyChannel);
    
catch ME
    % If reading fails (e.g., file not found, column missing), print
    % the error and use a default value to avoid crashing.
    warning('Error reading dummy channel from CSV: %s', ME.message);
    dummyChannel = 7; % Fallback channel
    fprintf("Falling back to default dummyChannel = %d\n", dummyChannel);
end
% <<< MODIFIED SECTION END >>>
%% 2) Parse NetSim XML (Wireless Devices Only)
fprintf("Parsing XML: %s (Wireless Devices Only)\n", xmlFile);
xDoc = xmlread(xmlFile);

devNodes = xDoc.getElementsByTagName('DEVICE');
numDevices = devNodes.getLength();
devices = [];

% Loop through all devices in the XML
for i = 0:numDevices-1
    dev = devNodes.item(i);
    
    % Get Device Type and skip if not wireless
    d.Device_Type = upper(char(dev.getAttribute('TYPE')));
    if ~strcmp(d.Device_Type, 'ACCESSPOINT') && ~strcmp(d.Device_Type, 'NODE')
        continue;
    end
    
    d.Device_ID   = str2double(char(dev.getAttribute('DEVICE_ID')));
    d.Device_Name = char(dev.getAttribute('DEVICE_NAME'));

    % Parse 3D Position
    posNode = dev.getElementsByTagName('POS_3D');
    if posNode.getLength() > 0
        pos = posNode.item(0);
        d.PosX = str2double(char(pos.getAttribute('X_OR_LON')));
        d.PosY = str2double(char(pos.getAttribute('Y_OR_LAT')));
        d.PosZ = str2double(char(pos.getAttribute('Z')));
    else
        [d.PosX, d.PosY, d.PosZ] = deal(0,0,0);
    end

    % Initialize default wireless params
    [d.TxPower, d.Channel, d.Band, d.ConnectedTo] = deal(NaN, NaN, NaN, '');
    
    % Find and parse wireless physical layer properties
    ifaceNodes = dev.getElementsByTagName('INTERFACE');
    for j = 0:ifaceNodes.getLength()-1
        iface = ifaceNodes.item(j);
        
        if strcmp(char(iface.getAttribute('INTERFACE_TYPE')), 'WIRELESS')
            layerNodes = iface.getElementsByTagName('LAYER');
            for k = 0:layerNodes.getLength()-1
                layer = layerNodes.item(k);
                
                if strcmp(char(layer.getAttribute('TYPE')), 'PHYSICAL_LAYER')
                    protProp = layer.getElementsByTagName('PROTOCOL_PROPERTY').item(0);
                    
                    d.TxPower = str2double(char(protProp.getAttribute('TX_POWER'))); % In mW
                    d.Band = str2double(char(protProp.getAttribute('FREQUENCY_BAND')));
                    
                    if strcmp(d.Device_Type, 'NODE')
                        d.ConnectedTo = char(protProp.getAttribute('CONNECTED_TO'));
                    end
                    
                    stdChannel = char(protProp.getAttribute('STANDARD_CHANNEL'));
                    channelParts = split(stdChannel, '_');
                    d.Channel = str2double(channelParts{1});
                    
                    break;
                end
            end
            break;
        end
    end
    
    devices = [devices; d]; %#ok<AGROW>
end

DeviceTable = struct2table(devices);
disp("Parsed Device Table (Wireless Only):");
disp(DeviceTable(strcmp(DeviceTable.Device_Type,'ACCESSPOINT'),:)); % Show APs
disp(DeviceTable(strcmp(DeviceTable.Device_Type,'NODE'),:)); % Show STAs

apRows  = find(strcmp(DeviceTable.Device_Type,'ACCESSPOINT'));
staRows = find(strcmp(DeviceTable.Device_Type,'NODE'));

if isempty(apRows) || isempty(staRows)
    error('No ACCESSPOINT or NODE entries found.');
end

fprintf("Detected %d APs and %d STAs in XML\n", numel(apRows), numel(staRows));

%% 3) Initialize simulator
wirelessnetworkSupportPackageCheck;
networkSimulator = wirelessNetworkSimulator.init;
simulationTime = 1; % seconds

%% 4) Create all Original and Dummy nodes
apNodes  = cell(numel(apRows),1);
staNodes = cell(numel(staRows),1);
dummyApNodes = cell(numel(apRows),1); % NEW
dummyStaNodes = cell(numel(staRows),1); % NEW

pairMap = zeros(numel(staRows),1); 
apMap = containers.Map; 

disp("Creating Original AP nodes...");
% --- Create Original APs ---
for i = 1:numel(apRows)
    r = apRows(i);
    txPower_dBm = 10 * log10(DeviceTable.TxPower(r));
    apConfig = wlanDeviceConfig( ...
        Mode="AP", ...
        BandAndChannel=[DeviceTable.Band(r), DeviceTable.Channel(r)], ...
        TransmitPower=txPower_dBm, ...
        InterferenceModeling="overlapping-adjacent-channel");
        
    apNodes{i} = wlanNode( ...
        Name=DeviceTable.Device_Name{r}, ...
        Position=[DeviceTable.PosX(r), DeviceTable.PosY(r), DeviceTable.PosZ(r)], ...
        DeviceConfig=apConfig, ...
        MACFrameAbstraction=false, ...
        PHYAbstractionMethod="none");
        
    apMap(apNodes{i}.Name) = i; % Store index
end

fprintf("Creating Dummy AP nodes on Channel %d...\n", dummyChannel);
% --- NEW: Create Dummy APs ---
for i = 1:numel(apRows)
    origAP = apNodes{i}; % Get the original AP
    
    % Create dummy config on the new channel
    dummyApConfig = wlanDeviceConfig( ...
        Mode="AP", ...
        BandAndChannel=[origAP.DeviceConfig.BandAndChannel(1), dummyChannel], ...
        TransmitPower=origAP.DeviceConfig.TransmitPower, ...
        InterferenceModeling="overlapping-adjacent-channel");
        
    dummyApNodes{i} = wlanNode( ...
        Name=[origAP.Name '_DUMMY'], ...
        Position=origAP.Position, ... % Same position
        DeviceConfig=dummyApConfig, ...
        MACFrameAbstraction=false, ...
        PHYAbstractionMethod="none");
end

disp("Creating Original STA nodes based on XML 'CONNECTED_TO' attribute...");
% --- Create Original STAs ---
for i = 1:numel(staRows)
    r = staRows(i);
    targetAPName = DeviceTable.ConnectedTo{r};
    
    if ~isKey(apMap, targetAPName)
        warning('STA %s wants to connect to %s, which does not exist. Skipping.', ...
            DeviceTable.Device_Name{r}, targetAPName);
        continue;
    end
    
    targetAPIndex = apMap(targetAPName);
    targetAP = apNodes{targetAPIndex};
    pairMap(i) = targetAPIndex;
    
    apBandAndChannel = targetAP.DeviceConfig.BandAndChannel;
    sPos = [DeviceTable.PosX(r), DeviceTable.PosY(r), DeviceTable.PosZ(r)];
    txPower_dBm = 10 * log10(DeviceTable.TxPower(r));

    staConfig = wlanDeviceConfig( ...
        Mode="STA", ...
        BandAndChannel=apBandAndChannel, ...
        TransmitPower=txPower_dBm, ...
        InterferenceModeling="overlapping-adjacent-channel");

    staNodes{i} = wlanNode( ...
        Name=DeviceTable.Device_Name{r}, ...
        Position=sPos, ...
        DeviceConfig=staConfig, ...
        MACFrameAbstraction=false, ...
        PHYAbstractionMethod="none");
        
    fprintf(" - STA %s will connect to AP %s (on Ch %d)\n", ...
        staNodes{i}.Name, targetAP.Name, apBandAndChannel(2));
end

fprintf("Creating Dummy STA nodes on Channel %d...\n", dummyChannel);
% --- NEW: Create Dummy STAs ---
for i = 1:numel(staRows)
    if isempty(staNodes{i})
        continue; % Skip if original STA wasn't created
    end
    origSTA = staNodes{i};
    
    % Get config from the original STA, but override channel
    dummyStaConfig = wlanDeviceConfig( ...
        Mode="STA", ...
        BandAndChannel=[origSTA.DeviceConfig.BandAndChannel(1), dummyChannel], ...
        TransmitPower=origSTA.DeviceConfig.TransmitPower, ...
        InterferenceModeling="overlapping-adjacent-channel");
        
    dummyStaNodes{i} = wlanNode( ...
        Name=[origSTA.Name '_DUMMY'], ...
        Position=origSTA.Position, ... % Same position
        DeviceConfig=dummyStaConfig, ...
        MACFrameAbstraction=false, ...
        PHYAbstractionMethod="none");
        
    % Get dummy AP name for logging
    origAPIndex = pairMap(i);
    dummyAP = dummyApNodes{origAPIndex};
    fprintf(" - STA %s will connect to AP %s (on Ch %d)\n", ...
        dummyStaNodes{i}.Name, dummyAP.Name, dummyChannel);
end

% Clean up any un-created nodes
validSTAs = ~cellfun(@isempty, staNodes);
staNodes = staNodes(validSTAs);
dummyStaNodes = dummyStaNodes(validSTAs);
pairMap = pairMap(validSTAs);

% The map for dummy STAs is identical to the original
dummyPairMap = pairMap; 

%% 5) Associate all nodes
fprintf("\nAssociating Original stations...\n");
for i = 1:numel(staNodes)
    ap = apNodes{pairMap(i)};
    sta = staNodes{i};
    associateStations(ap, sta, BandAndChannel=ap.DeviceConfig.BandAndChannel);
end
fprintf("Original association complete.\n");

fprintf("Associating Dummy stations...\n");
% --- NEW: Associate Dummy Network ---
for i = 1:numel(dummyStaNodes)
    dummyAP = dummyApNodes{dummyPairMap(i)};
    dummySTA = dummyStaNodes{i};
    associateStations(dummyAP, dummySTA, BandAndChannel=dummyAP.DeviceConfig.BandAndChannel);
end
fprintf("Dummy association complete.\n");

%% 6) Add bidirectional traffic
fprintf("Adding traffic with 1460-byte packets...\n");
% --- Original Traffic ---
for i = 1:numel(staNodes)
    ap = apNodes{pairMap(i)};
    sta = staNodes{i};

    ap2staTraffic = networkTrafficOnOff(OnTime=Inf, OffTime=0, DataRate=35000, PacketSize=1460);
    addTrafficSource(ap, ap2staTraffic, DestinationNode=sta);

    sta2apTraffic = networkTrafficOnOff(OnTime=Inf, OffTime=0, DataRate=35000, PacketSize=1460);
    addTrafficSource(sta, sta2apTraffic, DestinationNode=ap);
end

% --- NEW: Dummy Traffic ---
for i = 1:numel(dummyStaNodes)
    dummyAP = dummyApNodes{dummyPairMap(i)};
    dummySTA = dummyStaNodes{i};
    
    ap2staTraffic = networkTrafficOnOff(OnTime=Inf, OffTime=0, DataRate=35000, PacketSize=1460);
    addTrafficSource(dummyAP, ap2staTraffic, DestinationNode=dummySTA);

    sta2apTraffic = networkTrafficOnOff(OnTime=Inf, OffTime=0, DataRate=35000, PacketSize=1460);
    addTrafficSource(dummySTA, sta2apTraffic, DestinationNode=dummyAP);
end

%% 7) Add all nodes to simulator
allNodes = [apNodes; staNodes; dummyApNodes; dummyStaNodes];
addNodes(networkSimulator, allNodes);
fprintf("\nAdded %d total nodes to the simulator.\n", numel(allNodes));

%% 8) Optional: Capture IQ samples
enableIQSampleCapture = true;
nodes = networkSimulator.Nodes;
iqSampleObj = helperCaptureIQSamples.empty;

% This loop now automatically captures from dummy nodes too
for nodeIdx = 1:numel(nodes)*enableIQSampleCapture
    iqSampleObj(nodeIdx) = helperCaptureIQSamples(nodes{nodeIdx});
end
fprintf("Attached IQ capture object to all %d nodes.\n", numel(nodes));

%% 9) Run simulation
disp("Running WLAN simulation...");
run(networkSimulator, simulationTime);
disp("Simulation complete.");

%% 10) Print PHY Stats
fprintf("\n=== ORIGINAL AP PHY Stats ===\n");
for i = 1:numel(apNodes)
    s = statistics(apNodes{i});
    fprintf("%s (Ch: %d, Pwr: %.0fdBm): TX %d  RX %d  Dropped %d\n", ...
        apNodes{i}.Name, apNodes{i}.DeviceConfig.BandAndChannel(2), ...
        apNodes{i}.DeviceConfig.TransmitPower, ...
        s.PHY.TransmittedPackets, s.PHY.ReceivedPackets, s.PHY.DroppedPackets);
end

fprintf("\n=== ORIGINAL STA PHY Stats ===\n");
for i = 1:numel(staNodes)
    s = statistics(staNodes{i});
    fprintf("%s (Ch: %d, Pwr: %.0fdBm): TX %d  RX %d  Dropped %d\n", ...
        staNodes{i}.Name, staNodes{i}.DeviceConfig.BandAndChannel(2), ...
        staNodes{i}.DeviceConfig.TransmitPower, ...
        s.PHY.TransmittedPackets, s.PHY.ReceivedPackets, s.PHY.DroppedPackets);
end

% --- NEW: Dummy Stats ---
fprintf("\n=== DUMMY AP PHY Stats ===\n");
for i = 1:numel(dummyApNodes)
    s = statistics(dummyApNodes{i});
    fprintf("%s (Ch: %d, Pwr: %.0fdBm): TX %d  RX %d  Dropped %d\n", ...
        dummyApNodes{i}.Name, dummyApNodes{i}.DeviceConfig.BandAndChannel(2), ...
        dummyApNodes{i}.DeviceConfig.TransmitPower, ...
        s.PHY.TransmittedPackets, s.PHY.ReceivedPackets, s.PHY.DroppedPackets);
end

fprintf("\n=== DUMMY STA PHY Stats ===\n");
for i = 1:numel(dummyStaNodes)
    s = statistics(dummyStaNodes{i});
    fprintf("%s (Ch: %d, Pwr: %.0fdBm): TX %d  RX %d  Dropped %d\n", ...
        dummyStaNodes{i}.Name, dummyStaNodes{i}.DeviceConfig.BandAndChannel(2), ...
        dummyStaNodes{i}.DeviceConfig.TransmitPower, ...
        s.PHY.TransmittedPackets, s.PHY.ReceivedPackets, s.PHY.DroppedPackets);
end

disp('✅ Multi-AP simulation finished with shadow network.');
end