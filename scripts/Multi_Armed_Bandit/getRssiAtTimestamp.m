function rssiValue = getRssiAtTimestamp(targetApName, channelNumber, targetTimestamp)
    % Reads a specific CSV log file (with I/Q data) based on AP name and Channel number
    % and finds the RSSI at the closest available timestamp.
    %
    % Inputs:
    %   targetApName (string):    The name of the AP (e.g., 'Access_Point_1')
    %   channelNumber (double):   The channel number (e.g., 1 or 6)
    %   targetTimestamp (double): The timestamp to search near (e.g., 2.5)
    %
    % Output:
    %   rssiValue (double):       The calculated RSSI (in dBm), or NaN if not found.

    
    % --- ASSUMPTIONS ---
    % Assumes CSVs have columns: 'Timestamp', 'I', 'Q'
    % If your columns are different, RENAME THEM HERE:
    col_Time = 'Timestamp_s_';
    col_I = 'Real';
    col_Q = 'Imag';
    
    % --- Step 0: Set default return value ---
    rssiValue = NaN; 
    
    % --- Step 1: Construct the dynamic file path ---
    try
        fileName = sprintf('%s_%d.csv', targetApName, channelNumber);
        %csvFile = fullfile(logDirectory, fileName);
        csvFile=fileName;
    catch
        fprintf('Error: Could not construct file path. Check inputs.\n');
        return;
    end
    
    % --- Step 2: Read the table ---
    try
        T = readtable(csvFile);
        fprintf('Info: Successfully read file: %s\n', csvFile);
    catch
        fprintf('Error: Could not read file: %s\n', csvFile);
        fprintf('       (Check if file exists and path is correct)\n');
        return; % Returns rssiValue (NaN)
    end
    
    % --- Step 3: Check if required columns exist ---
    requiredCols = {col_Time, col_I, col_Q};
    if ~all(ismember(requiredCols, T.Properties.VariableNames))
        fprintf('Error: File is missing one of the required columns: %s, %s, or %s\n', ...
                col_Time, col_I, col_Q);
        fprintf('       Available columns are:\n');
        disp(T.Properties.VariableNames);
        return; % Returns rssiValue (NaN)
    end
    
    % --- Step 4: Find the closest timestamp ---
    timestamps = T.(col_Time);
    
    % Calculate the absolute difference from the target time
    [timeDifference, minIndex] = min(abs(timestamps - targetTimestamp));
    
    % --- Step 5: Get I/Q at that timestamp and calculate RSSI ---
    closestTimestamp = T.(col_Time)(minIndex);
    
    % Get the I and Q values from the chosen row
    i_val = T.(col_I)(minIndex);
    q_val = T.(col_Q)(minIndex);
    
    % Calculate instantaneous power in linear units (e.g., mW)
    % Power = I^2 + Q^2
    power_mW = i_val^2 + q_val^2;
    
    % Convert power to dBm. Add 'eps' (a tiny number) to avoid log10(0)
    rssiValue = 10 * log10(power_mW + eps);
    
    % Print a message to confirm what was found
    fprintf('Info: Found sample at Timestamp %.4f s (Target was %.4f s)\n', ...
            closestTimestamp, targetTimestamp);
    fprintf('Info: Calculated RSSI %.2f dBm from I=%.2f, Q=%.2f\n', ...
            rssiValue, i_val, q_val);
            
end